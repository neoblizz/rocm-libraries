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

Fail closed (feature-enable phase 3; codex-review round 33's eight accepted mocks,
codex-review-2 rounds 13-14's summary / validation / timing / framing corruptions):
  * every call whose output is used must exit 0, print exactly ONE result header
    (unique columns) and ONE row right after it, and exactly ONE well-formed
    listing (index, UID, name, kernel, once each; the index an integer) equal to
    the identity recorded for the arm, kernel symbol included; no failure text
    ("check failed", errors, exceptions) on stdout or stderr;
  * the row must be the requested problem (m, n, k, batch, transposes, types,
    alpha, beta, activation) and its Gflops must agree with its `us`;
  * validation passes only with norm_error in [0, limit) (the bench's own
    norm_tolerance), a numeric allclose pair, rc 0 (rc 2 = FAIL);
  * the Stream-K launch summary must be the only one, every field once and
    inside it, and free of contradictions (summary_problems: grid vs fallback
    flags, split vs grid/tiles, items vs split, workspace vs partials, dpOnly vs
    its sources, isDynamic vs EffectiveWorkAssignment and the kernel's own
    WorkAssignment, work-queue fields only on dynamic launches); the launched
    kernel must be the listed one; sk_ran needs all of it and final > 0;
  * v5 (codex-review-2 rounds 21/25/29): a dynamic launch must report the
    per-XCD queue count compiled for the kernel's ISA (8 on gfx942/gfx950) and,
    unless the kernel is Hybrid, tree reduction; the requested WorkAssignment
    must be the kernel name's WA token; a timing or validation call that prints
    a launch summary other than the arm's probed one is rejected; every accepted
    timing slot is also written to the log (`## time ARM bB pP ok index= uid= us=`)
    so tools/feature_enable_p2.py analyze can join timing.csv to it;
  * v6 (codex-review-2 rounds 30/37): a UID must be the canonical nonzero 64-bit
    `0u` base62 form (argument_model.hpp format_solution_uid); the row must also
    carry the leading dimensions and strides the arguments imply, the swizzle
    flags, and the call's rotating/flush/GPU-timer settings; validation needs an
    allclose pair from the bench's own tolerance list (allclose.hpp:
    allclose_tolerances, 1 = failed) and a CPU time whose rate agrees with it; a
    dynamic launch's grid cannot exceed its items without an override
    (StreamK.cpp:343-344) and its ideal partials bytes must be MT0 x MT1 x
    compute bytes x slots (ContractionSolution.cpp partialTileSize,
    Solution.py _WorkspaceSizePerElemC); meta.csv records each cell's args;
  * a timing slot failing any check is dropped (logged), so the cell is
    'incomplete', never 'measured'.
Cells file: `cell|args|skip reason|inc name|MT|sk3 name|sk5_ws name[|arm=name ...]`;
extra edits (e.g. sk4=..., sk4_ws=...) are probed at inc+1 .. inc+max(4, N+2) by exact name.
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


#: hipblaslt-bench --print_kernel_info identity lines (argument_model.hpp), one each
#: per listing, in this order. Anything else that mentions --Solution/--kernel is
#: malformed and rejects the call (a decimal index, a second UID, ...).
IDENT_LINE = {
    "index": re.compile(r"^\s*--Solution index:\s*(\d+)\s*$"),
    "uid": re.compile(r"^\s*--Solution UID:\s*(\S+)\s*$"),
    "name": re.compile(r"^\s*--Solution name:\s*(\S+)\s*$"),
    "kernel": re.compile(r"^\s*--kernel name:\s*(\S+)\s*$"),
}
IDENT_ANY = re.compile(r"--\s*(?:solution|kernel)\b", re.I)


def parse_listings_strict(out):
    """([{index, uid, name, kernel}], problems) for every solution listing."""
    res, problems, cur = [], [], None
    for line in out.splitlines():
        if not IDENT_ANY.search(line):
            continue
        key = m = None
        for k, pat in IDENT_LINE.items():
            m = pat.match(line)
            if m:
                key = k
                break
        if key is None:
            problems.append(f"malformed identity line {line.strip()[:60]!r}")
        elif key == "index":
            cur = {"index": int(m.group(1)), "uid": "", "name": "", "kernel": ""}
            res.append(cur)
        elif cur is None:
            problems.append(f"{key} line before any solution index")
        elif cur[key]:
            problems.append(f"second {key} line in one listing")
        else:
            cur[key] = m.group(1)
    for r in res:
        missing = [k for k in ("uid", "name", "kernel") if not r[k]]
        if missing:
            problems.append(f"listing {r['index']} lacks {'/'.join(missing)}")
        elif not uid_ok(r["uid"]):
            problems.append(f"listing {r['index']} UID {r['uid'][:20]!r} is not a canonical "
                            "nonzero 64-bit 0u base62 UID")
    return res, problems


#: argument_model.hpp format_solution_uid / SolutionIdGen.py encode_solution_uid:
#: "0u" then base62 digits, no leading zero; a zero UID prints no UID line.
UID_FORM = re.compile(r"0u[1-9A-Za-z][0-9A-Za-z]{0,10}")
BASE62 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"


def uid_ok(uid):
    if not UID_FORM.fullmatch(uid or ""):
        return False
    v = 0
    for ch in uid[2:]:
        v = v * 62 + BASE62.index(ch)
    return 0 < v < 2 ** 64


def parse_listings(out):
    """[{index, uid, name, kernel}] for every solution listing of --print_kernel_info
    output (argument_model.hpp prints index, UID when nonzero, name, kernel name)."""
    return parse_listings_strict(out)[0]


def parse_kernels(out):
    """[(solution_index, solution_name)] from --print_kernel_info output."""
    return [(r["index"], r["name"]) for r in parse_listings(out) if r["name"]]


def kernel_matches(kernel, name):
    """The kernel symbol is the solution name minus its run-time dispatch tokens
    (GSU<n>, SU/SUM/SUS, WGM, ...): its _-tokens must be a subsequence of the
    name's. A stale or foreign symbol fails."""
    toks = iter(ident(name).split("_"))
    return bool(kernel) and all(t in toks for t in ident(kernel).split("_"))


def check_listing(rc, out, want):
    """'' when the call exited 0 and printed exactly one well-formed solution listing
    equal to want = {index, name, uid[, kernel]} (a UID is required); else the reason."""
    if rc != 0:
        return f"rc={rc}"
    ls, problems = parse_listings_strict(out)
    if problems:
        return problems[0]
    if len(ls) != 1:
        return f"{len(ls)} solution listings"
    got = ls[0]
    if got["index"] != want["index"]:
        return f"index {got['index']} != {want['index']}"
    if ident(got["name"]) != ident(want["name"]):
        return "solution name differs"
    if not want.get("uid") or got["uid"] != want["uid"]:
        return f"UID {got['uid'] or 'missing'} != {want.get('uid') or 'missing'}"
    if want.get("kernel") and got["kernel"] != want["kernel"]:
        return "kernel symbol differs from the one recorded for this arm"
    if not kernel_matches(got["kernel"], want["name"]):
        return "kernel symbol is not the solution's"
    return ""


# --- the result row -----------------------------------------------------------
HEADER_LINE = re.compile(r"^\s*\[(\d+)\]:(.*)$")
REQUIRED_COLS = ("transA", "transB", "grouped_gemm", "batch_count", "m", "n", "k", "alpha",
                 "beta", "a_type", "b_type", "c_type", "d_type", "compute_type",
                 "activation_type", "hipblaslt-Gflops", "us")
VALIDATE_COLS = ("norm_error", "atol", "rtol")
#: words that make a call's output unusable even at exit 0 ("norm check failed",
#: "allclose check failed", exceptions, ...). Header, row and identity lines are
#: not scanned (norm_error is a column name).
ERROR_TEXT = re.compile(r"(?i)\b(?:fail\w*|error\w*|exception\w*|abort\w*|mismatch\w*|invalid|"
                        r"segmentation|core dumped|not supported|unsupported|nan)\b")
#: norm.hpp norm_tolerance(hipDataType), by hipblaslt-bench type name (auxiliary.hpp).
NORM_TOL = {"f32_r": 1e-5, "f64_r": 1e-12, "f32_c": 1e-5, "f64_c": 1e-12, "f16_r": 0.01,
            "bf16_r": 0.1, "f8_fnuz_r": 0.125, "f8_r": 0.125, "bf8_fnuz_r": 0.25,
            "bf8_r": 0.25, "i32_r": 1e-4, "i8_r": 0.01, "f4_r": 0.3, "f6_r": 0.5, "bf6_r": 0.5}


def norm_limit(problem):
    """norm.hpp norm_tolerance(outputType, compute_type, A, B): the per-batch limit
    hipblaslt-bench -v holds D's norm_error to; 0 = no limit (cannot pass)."""
    tol = max(NORM_TOL.get(problem.get(t) or "", 0.0) for t in ("d_type", "a_type", "b_type"))
    if problem.get("compute_type") == "f32_bf16_r" and problem.get("d_type") == "f32_r":
        tol = max(tol, 0.5)
    return tol


#: compute-type spellings the bench parses to one hipblasComputeType_t, printed
#: back canonically (hipblaslt_type_strings.hpp string_to_hipblas_computetype).
COMPUTE_ALIAS = {"s": "f32_r", "c": "f32_r", "f32_c": "f32_r", "x": "xf32_r",
                 "d": "f64_r", "z": "f64_r", "f64_c": "f64_r", "i": "i32_r"}


def problem_from_args(pargs):
    """(the result-row values the cell's own arguments imply, missing flags)."""
    def val(flag, default=None):
        if flag in pargs:
            i = pargs.index(flag)
            return pargs[i + 1] if i + 1 < len(pargs) else None
        return default
    want = {"m": val("-m"), "n": val("-n"), "k": val("-k"),
            "batch_count": val("--batch_count", "1"), "transA": val("--transA", "N"),
            "transB": val("--transB", "N"), "a_type": val("--a_type"), "b_type": val("--b_type"),
            "c_type": val("--c_type"), "d_type": val("--d_type"),
            "compute_type": val("--compute_type"), "alpha": val("--alpha", "1"),
            "beta": val("--beta", "0"), "activation_type": val("--activation_type", "none"),
            "grouped_gemm": "0"}
    if want["compute_type"] is not None:
        want["compute_type"] = COMPUTE_ALIAS.get(want["compute_type"], want["compute_type"])
    missing = [k for k, v in want.items() if v is None]
    if not missing:
        # leading dimensions and strides the bench derives when not given
        # (testing_matmul.hpp:3091-3116: A is m x k unless transposed, etc.)
        m, n, k = (int(want[x]) for x in ("m", "n", "k"))
        a_rows, a_cols = (m, k) if want["transA"] == "N" else (k, m)
        b_rows, b_cols = (k, n) if want["transB"] == "N" else (n, k)
        lds = {"lda": a_rows, "ldb": b_rows, "ldc": m, "ldd": m}
        cols = {"lda": a_cols, "ldb": b_cols, "ldc": n, "ldd": n}
        for ld, st in (("lda", "stride_a"), ("ldb", "stride_b"), ("ldc", "stride_c"),
                       ("ldd", "stride_d")):
            want[ld] = val("--" + ld, str(lds[ld]))
            want[st] = val("--" + st, str(int(want[ld]) * cols[ld]))
        want["swizzle_a"] = flag_bool(pargs, "--swizzleA")
        want["swizzle_b"] = flag_bool(pargs, "--swizzleB")
    return want, missing


def flag_bool(argv, flag, default="0"):
    """'1'/'0' as the bench prints a bool option (client.cpp): given alone or with a
    true value it is 1."""
    if flag not in argv:
        return default
    i = argv.index(flag)
    nxt = argv[i + 1] if i + 1 < len(argv) else ""
    return "0" if nxt.lower() in ("0", "false", "no", "off") else "1"


def call_settings(argv):
    """Result-row columns the call's timing flags imply (client.cpp: --rotating MB,
    --flush, --use_gpu_timer). A default the environment can change (the tuning
    file) is taken as unset, so such a run disagrees and is rejected."""
    rot = argv[argv.index("--rotating") + 1] if "--rotating" in argv[:-1] else "0"
    return {"rotating_buffer": rot, "flush": flag_bool(argv, "--flush"),
            "use_gpu_timer": flag_bool(argv, "--use_gpu_timer")}


def _num(v):
    """float or complex value of a printed scalar ('1', '(1,0)'); None if neither."""
    v = str(v).strip()
    try:
        return float(v)
    except ValueError:
        pass
    m = re.fullmatch(r"\(\s*([^,()]+)\s*,\s*([^,()]+)\s*\)", v)
    if m:
        try:
            return complex(float(m.group(1)), float(m.group(2)))
        except ValueError:
            return None
    return None


def _same(got, want):
    a, b = _num(got), _num(want)
    if a is not None and b is not None:
        return a == b
    return str(got).strip() == str(want).strip()


def parse_result(out, err=""):
    """(row, problems) for a single-solution call: exactly one result header with
    unique columns (all of REQUIRED_COLS), exactly one row of as many fields right
    after it, no other row-like line, no failure text in stdout or stderr."""
    lines = out.splitlines()
    heads = [i for i, line in enumerate(lines) if HEADER_LINE.match(line)]
    if len(heads) != 1:
        return None, [f"{len(heads)} result headers"]
    i = heads[0]
    m = HEADER_LINE.match(lines[i])
    problems = [] if m.group(1) == "0" else [f"result header [{m.group(1)}]"]
    hdr = [c.strip() for c in m.group(2).split(",")]
    if len(set(hdr)) != len(hdr):
        problems.append("duplicate result columns")
    missing = [c for c in REQUIRED_COLS if c not in hdr]
    if missing:
        problems.append("result lacks " + ",".join(missing))
    if i + 1 >= len(lines):
        return None, problems + ["no result row"]
    cols = split_csv(lines[i + 1].strip())
    if len(cols) != len(hdr):
        problems.append(f"result row has {len(cols)} fields for {len(hdr)} columns")
    row = dict(zip(hdr, cols))
    for j, line in enumerate(lines):
        if j in (i, i + 1) or IDENT_ANY.search(line):
            continue
        if line.count(",") >= 8:
            problems.append("a second result-like row")
        elif ERROR_TEXT.search(line):
            problems.append(f"failure text: {line.strip()[:80]!r}")
    for line in err.splitlines():
        if ERROR_TEXT.search(line):
            problems.append(f"failure text on stderr: {line.strip()[:80]!r}")
    return row, problems


def row_problems(row, problem, validate=False):
    """Contradictions between a result row and the requested problem: m, n, k,
    batch, transposes, types, alpha, beta, activation; a rate whose sign or units
    disagree with `us` (Gflops = flops * batch / us / 1e3, testing_matmul.hpp and
    argument_model.hpp); with validate, a missing, negative, non-finite or
    over-limit norm_error and a failed or non-numeric allclose pair."""
    p = []
    for key, want in problem.items():
        if key not in row:
            p.append(f"no {key} column")
        elif not _same(row[key], want):
            p.append(f"{key}={row[key]!r} but the call asked {want!r}")
    if p:
        return p
    try:
        us, gflops = float(row["us"]), float(row["hipblaslt-Gflops"])
        m, n, k, b = (int(problem[x]) for x in ("m", "n", "k", "batch_count"))
    except (KeyError, ValueError):
        return ["unparsed us/Gflops/size"]
    if not (0 < us < float("inf")):
        return [f"us={row['us']}"]
    mult = 8 if str(problem["a_type"]).endswith("_c") else 2
    expect = mult * m * n * max(k, 1) * b / (us * 1e3)
    if not (0 < gflops < float("inf")) or abs(gflops - expect) > 0.01 * expect:
        p.append(f"Gflops {row['hipblaslt-Gflops']} disagrees with us {row['us']} "
                 f"(expected {expect:.6g})")
    if "hipblaslt-GB/s" in row:
        try:
            gbs = float(row["hipblaslt-GB/s"])
        except ValueError:
            gbs = -1.0
        if not (0 < gbs < float("inf")):
            p.append(f"GB/s={row['hipblaslt-GB/s']!r}")
    if validate:
        missing = [c for c in VALIDATE_COLS if c not in row]
        if missing:
            return p + ["validation lacks " + ",".join(missing)]
        try:
            norm = float(row["norm_error"])
        except ValueError:
            norm = float("nan")
        limit = norm_limit(problem) * max(b, 1)
        if not (0 <= norm < limit):
            p.append(f"norm_error {row['norm_error']} outside [0, {limit:g})")
        for c in ("atol", "rtol"):
            try:
                v = float(row[c])
            except ValueError:
                v = float("nan")
            # allclose.hpp allclose_tolerances(): the first passing pair of
            # 1e-6..1e-1, 1 when none passes, 0 only for an empty matrix
            if not any(v == t for t in ALLCLOSE_PASS):
                p.append(f"{c}={row[c]!r} (allclose failed or not a bench tolerance)")
        try:
            cpu_us, cpu_gf = float(row["CPU-us"]), float(row["CPU-Gflops"])
        except (KeyError, ValueError):
            return p + ["validation lacks a numeric CPU-us/CPU-Gflops"]
        if not (0 < cpu_us < float("inf")):
            p.append(f"CPU-us={row['CPU-us']}")
        else:
            cexp = mult * m * n * max(k, 1) * b / (cpu_us * 1e3)
            if not (0 < cpu_gf < float("inf")) or abs(cpu_gf - cexp) > 0.01 * cexp:
                p.append(f"CPU-Gflops {row['CPU-Gflops']} disagrees with CPU-us {row['CPU-us']}")
    return p


ALLCLOSE_PASS = (1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1)


def summary_mismatch(err, probe):
    """'' when the call printed no launch summary, or exactly the arm's probed one
    (probe = parse_sk_summary_strict fields of the arm's summary call); else why.
    A timing or validation call that reports a different launch path than the
    probe cannot be attributed to the probed path."""
    if probe is None:
        return ""
    fields, sprob = parse_sk_summary_strict(err)
    if fields.get("n_summaries", 0) == 0 and not sprob:
        return ""
    if sprob:
        return "launch summary in the call: " + sprob[0]
    if ({k: v for k, v in fields.items() if k != "n_summaries"}
            != {k: v for k, v in probe.items() if k != "n_summaries"}):
        return "the call's launch summary differs from the arm's probed summary"
    return ""


def check_call(rc, out, want, err="", problem=None, validate=False, summary=None):
    """(us, '') when the call exited 0 and printed exactly one well-formed result row
    for the requested problem (rate consistent with `us`) and exactly one listing
    equal to want = {index, name, uid[, kernel]}, with no failure text, and (given
    the arm's probed `summary`) no launch summary other than that one; else
    (None, reason). Fail closed: anything missing, duplicated or contradictory
    rejects the call."""
    if rc != 0:
        return None, f"rc={rc}"
    why = summary_mismatch(err, summary)
    if why:
        return None, why
    row, problems = parse_result(out, err)
    if problems:
        return None, problems[0]
    if problem is None:
        return None, "no requested problem to check the row against"
    p = row_problems(row, problem, validate)
    if p:
        return None, p[0]
    why = check_listing(rc, out, want)
    return (None, why) if why else (float(row["us"]), "")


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


SUMMARY_HEAD = re.compile(r"^TensileLite::StreamK LAUNCH SUMMARY\s+kernel='([^']*)'\s*$")
STRATEGY_LINE = re.compile(r"^  TileProcessingStrategy=(\w+) WorkAssignment=(\w+) "
                           r"EffectiveWorkAssignment=(\w+)\s*$")
SECTION_LINE = re.compile(r"^  [A-Za-z][\w -]*(?: \([\w=]+\))?:\s*$")
FIELD_LINE = re.compile(r"^    (\S+) *= (.*?)\s*$")
NA_LINE = re.compile(r"^    NA \(work-queues not used\)\s*$")
#: ContractionSolution::printStreamKLaunchSummary prints every one of these on
#: every non-cluster launch (ContractionSolution.cpp, "LAUNCH SUMMARY").
SUMMARY_KEYS = ("kernel", "strategy", "requested", "effective", "reduction", "isDynamic",
                "selected", "final", "changedBy", "tiles", "skTiles", "skSplit", "totalItems",
                "partials", "allocated", "required", "ideal", "given", "dpOnly", "source",
                "forceDPOnly", "streamKDP", "fixedGrid", "workspaceDPFallback",
                "treeBoundsFallback", "clusterDPMulticast")
YES_NO = ("isDynamic", "partials", "allocated", "dpOnly", "forceDPOnly", "streamKDP",
          "fixedGrid", "workspaceDPFallback", "treeBoundsFallback", "clusterDPMulticast")


def parse_sk_summary_strict(err):
    """(fields, problems) of the Stream-K launch summary on stderr. Every field must
    sit inside the one summary block, once; numQueues(NUM_XCD) is read as
    numQueues. A second summary, a repeated or stray field, or a line the printer
    never emits is a problem."""
    d, problems = {}, []
    lines = err.splitlines()
    heads = [i for i, line in enumerate(lines) if "LAUNCH SUMMARY" in line]
    d["n_summaries"] = len(heads)
    if not heads:
        stray = [line for line in lines if "WorkAssignment=" in line or FIELD_LINE.match(line)]
        return d, (["summary fields without a summary header"] if stray else [])
    if len(heads) > 1:
        problems.append(f"{len(heads)} launch summaries")
    i = heads[0]
    m = SUMMARY_HEAD.match(lines[i])
    if m:
        d["kernel"] = m.group(1)
    else:
        problems.append("malformed summary header")
    j = i + 1
    while j < len(lines) and lines[j].startswith("  "):
        line = lines[j]
        st, f = STRATEGY_LINE.match(line), FIELD_LINE.match(line)
        if st:
            if "effective" in d:
                problems.append("second assignment line")
            d["strategy"], d["requested"], d["effective"] = st.groups()
        elif f:
            key = "numQueues" if f.group(1) == "numQueues(NUM_XCD)" else f.group(1)
            if key in d:
                problems.append(f"summary key {key} repeated")
            d[key] = f.group(2)
        elif not (SECTION_LINE.match(line) or NA_LINE.match(line)):
            problems.append(f"unexpected summary line {line.strip()[:50]!r}")
        j += 1
    for k, line in enumerate(lines):
        if i <= k < j:
            continue
        if "WorkAssignment=" in line or "TileProcessingStrategy=" in line or FIELD_LINE.match(line):
            problems.append(f"summary field outside the summary: {line.strip()[:50]!r}")
    return d, problems


#: Per-XCD work queues compiled into a dynamic kernel: rocisa archCaps["NumXCD"]
#: is 8 on gfx942/gfx950 and 1 elsewhere (rocisa/include/hardware_caps.hpp:621,
#: Components/WorkAssignment.py:416-420). The host prints
#: StreamK::Dynamic::bakedQueueCount() (origami get_default_num_xcds: 8 for both,
#: shared/origami/src/origami/hardware.cpp:229-235) and excludes the solution when
#: the device's NUM_XCD differs (StreamK.cpp:207-217). Other ISAs: no expectation,
#: so a dynamic launch there is refused.
COMPILED_QUEUES = {"ISA942": 8, "ISA950": 8}
#: Kernel-name WorkAssignment token -> the summary's requested WorkAssignment
#: (StreamK.hpp:31 enum; Naming of the WA parameter).
WA_TOKEN = {"WASG": "StaticGrid", "WADWQ": "DynamicWorkQueue", "WAH": "Hybrid"}


def expected_queues(kernel):
    toks = [t for t in (kernel or "").split("_") if re.fullmatch(r"ISA\d+", t)]
    return COMPILED_QUEUES.get(toks[0]) if len(toks) == 1 else None


def summary_problems(d):
    """Contradictions inside one launch summary (printStreamKLaunchSummary and
    StreamK::Decisions): fields that cannot all hold for one launch. Spatial-cluster
    launches are out of scope and rejected."""
    p = [f"summary lacks {k}" for k in SUMMARY_KEYS if k not in d]
    if p:
        return p
    if any(k in d for k in ("physicalWGs", "logicalClusters", "spatialBlocks")):
        return ["spatial-cluster launch (not covered)"]
    n = {}
    for k in ("selected", "final", "tiles", "skTiles", "skSplit", "totalItems", "preFallback",
              "numQueues", "dynamicPartialsSlots"):
        if k in d:
            if not re.fullmatch(r"\d+", d[k]):
                p.append(f"{k}={d[k]!r} is not a count")
            else:
                n[k] = int(d[k])
    p += [f"{k}={d[k]!r} is not yes/no" for k in YES_NO if d[k] not in ("yes", "no")]
    b = {}
    for k in ("required", "ideal", "given"):
        m = re.fullmatch(r"(\d+) \((?:\d+ B|\d+\.\d\d [KMGT]iB)\)", d[k])
        if m:
            b[k] = int(m.group(1))
        elif k == "given" and d[k] == "unbounded":
            b[k] = float("inf")
        else:
            p.append(f"{k}={d[k]!r} is not a byte count")
    if p:
        return p
    yes = lambda k: d[k] == "yes"  # noqa: E731
    if d["strategy"] != "StreamK":
        p.append("TileProcessingStrategy is not StreamK")
    if d["effective"] not in ("StaticGrid", "DynamicWorkQueue"):
        p.append(f"EffectiveWorkAssignment={d['effective']}")
    dyn = yes("isDynamic")
    if dyn != (d["effective"] == "DynamicWorkQueue"):
        p.append("isDynamic contradicts EffectiveWorkAssignment")
    if (d["requested"] == "DynamicWorkQueue" and not dyn) or (d["requested"] == "StaticGrid" and dyn):
        p.append(f"a {d['requested']} kernel reported isDynamic={d['isDynamic']}")
    if d["reduction"] not in ("tree", "parallel(DP)"):
        p.append(f"reduction={d['reduction']!r}")
    ladder = ("workspaceDP" if yes("workspaceDPFallback") else "clusterDPMulticast"
              if yes("clusterDPMulticast") else "treeBounds" if yes("treeBoundsFallback")
              else "fixedGrid" if yes("fixedGrid") else "none")
    if d["changedBy"] != ladder:
        p.append(f"changedBy={d['changedBy']} but the fallback flags give {ladder}")
    if n["final"] <= 0 or n["tiles"] <= 0:
        p.append("empty grid or no tiles")
    if ladder in ("none", "fixedGrid") and n["final"] != n["selected"]:
        p.append(f"final {n['final']} != selected {n['selected']} with no grid fallback")
    if "preFallback" in d and not yes("treeBoundsFallback"):
        p.append("preFallback printed without a tree-bounds fallback")
    toks = [t for t in d.get("kernel", "").split("_") if t in WA_TOKEN]
    if len(toks) > 1:
        p.append("kernel name carries two WorkAssignment tokens")
    elif toks and WA_TOKEN[toks[0]] != d["requested"]:
        p.append(f"requested {d['requested']} but the kernel is {toks[0]}")
    if dyn:
        if "numQueues" not in n or n["numQueues"] <= 0 or "dynamicPartialsSlots" not in n:
            p.append("dynamic launch without its work-queue fields")
        elif n["dynamicPartialsSlots"] != n["skTiles"] * n["skSplit"]:
            p.append("dynamicPartialsSlots != skTiles * skSplit")
        q = expected_queues(d.get("kernel"))
        if q is None:
            p.append("no compiled work-queue count for this kernel's ISA")
        elif n.get("numQueues") != q:
            p.append(f"numQueues {n.get('numQueues')} != the {q} per-XCD queues compiled "
                     "for this ISA")
        # computeSplit reduces in parallel only when allowParallel, which needs a
        # Hybrid solution (ContractionSolution.cpp:8001-8002); else tree
        # (StreamK.hpp:245-248), and parallel splits every tile in >= 2 parts
        # (StreamK.cpp canReduceInParallel).
        if d["reduction"] != "tree" and d["requested"] != "Hybrid":
            p.append(f"a {d['requested']} dynamic launch reduces by tree, not {d['reduction']}")
        if d["reduction"] == "parallel(DP)" and (n["skTiles"] != n["tiles"] or n["skSplit"] < 2):
            p.append("dynamic parallel reduction without every tile split")
        if n["skTiles"] > n["tiles"]:
            p.append("more split tiles than tiles")
        if n["totalItems"] != n["tiles"] - n["skTiles"] + n["skTiles"] * n["skSplit"]:
            p.append("totalItems contradicts tiles, skTiles and skSplit")
        if "numQueues" in n and n["final"] < min(n["totalItems"], n["numQueues"]):
            p.append("grid leaves a work queue without a home workgroup")
        # the decomposition's grid is min(items, resident bound) (StreamK.cpp:343-344)
        if ladder == "none" and n["final"] > n["totalItems"]:
            p.append(f"dynamic grid {n['final']} exceeds its {n['totalItems']} items "
                     "with no override")
    else:
        if "numQueues" in d or "dynamicPartialsSlots" in d:
            p.append("work-queue fields on a static launch")
        if n["totalItems"] != n["tiles"]:
            p.append("static totalItems != tiles")
        want = n["final"] // n["tiles"] if d["reduction"] == "parallel(DP)" and n["tiles"] else 1
        if n["skSplit"] != want:
            p.append(f"skSplit {n['skSplit']} contradicts grid/tiles ({want})")
    if yes("partials") != (n["skTiles"] > 0):
        p.append("partials contradicts skTiles")
    if yes("allocated") != (b["required"] > 0):
        p.append("allocated contradicts required")
    if b["required"] not in (0, b["ideal"]):
        p.append("required is neither 0 nor ideal")
    if b["given"] < b["required"]:
        p.append("given workspace below required")
    if yes("dpOnly") != (yes("forceDPOnly") or yes("streamKDP") or yes("workspaceDPFallback")):
        p.append("dpOnly contradicts its sources")
    if (d["source"] == "none") == yes("dpOnly"):
        p.append("dpOnly source contradicts dpOnly")
    return p


#: ComputeDataType.numBytes() by the bench's canonical compute type; complex
#: problems (a_type *_c) take twice (Solution.py _WorkspaceSizePerElemC).
COMPUTE_BYTES = {"f32_r": 4, "xf32_r": 4, "f64_r": 8, "i32_r": 4, "f16_r": 2, "bf16_r": 2}


def dynamic_bytes_problems(d, problem):
    """A dynamic launch's ideal partials bytes are its slots x MT0 x MT1 x the
    compute type's bytes (ContractionSolution.cpp streamKDynamicDecomposition /
    partialTileSize, origami streamk.cpp partial_tile_bytes); [] when they are."""
    if d.get("isDynamic") != "yes":
        return []
    mt = re.search(r"_MT(\d+)x(\d+)x\d+_", "_" + (d.get("kernel") or "") + "_")
    e = COMPUTE_BYTES.get((problem or {}).get("compute_type") or "")
    m = re.fullmatch(r"(\d+) \(.*\)", d.get("ideal", ""))
    if not (mt and e and m and re.fullmatch(r"\d+", d.get("dynamicPartialsSlots", ""))):
        return ["cannot check the dynamic partials bytes (macro tile, compute type, ideal, slots)"]
    if str((problem or {}).get("a_type", "")).endswith("_c"):
        e *= 2
    want = int(mt.group(1)) * int(mt.group(2)) * e * int(d["dynamicPartialsSlots"])
    if int(m.group(1)) != want:
        return [f"ideal partials {m.group(1)} B != slots x MT0 x MT1 x {e} B = {want}"]
    return []


def parse_sk_summary(err):
    """Fields of the launch summary (parse_sk_summary_strict), for meta.csv."""
    return parse_sk_summary_strict(err)[0]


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
        m = {"cell": cell, "status": "", "parser": "paren-aware-v2", "guard": "fail-closed-v6",
             "env": " ".join(f"{k}={v}" for k, v in sorted(extra_env.items())),
             "common": a.common, "args": args}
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
        problem, pmissing = problem_from_args(pargs)
        if pmissing:
            m["status"] = "invalid: cell args lack " + ",".join(pmissing)
            write_meta(out, meta_rows)
            continue
        problem.update(call_settings(pargs + common))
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
        ls, lprob = parse_listings_strict(so)
        m["n_solutions_listed"] = len(ls)
        if rc != 0:
            refuse(f"not run: discovery failed rc={rc} ({(se.strip().splitlines() or [''])[-1][:120]})")
            continue
        if lprob:
            refuse(f"invalid: malformed discovery listing ({lprob[0]})")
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
        syms = {x["kernel"] for x in hits if x["index"] == ii}
        if len(uids) != 1 or "" in uids:
            refuse("invalid: incumbent UID missing or inconsistent")
            continue
        if len(syms) != 1 or not kernel_matches(next(iter(syms)), inc_name):
            refuse("invalid: incumbent kernel symbol missing, inconsistent or not the solution's")
            continue
        arms = {"inc": {"index": ii, "name": inc_name, "uid": uids.pop(), "kernel": syms.pop()}}
        m.update(inc_index=ii, inc_kernel=inc_name, inc_uid=arms["inc"]["uid"],
                 inc_symbol=arms["inc"]["kernel"])
        used = {ii}
        for arm, want in edits:
            got = None
            # mklogic writes the incumbent then every variant it emitted, so an
            # edit sits within inc+1 .. inc+span even when the cells line omits a
            # variant (an exact name match decides; the span only bounds probing)
            span = max(4, len(edits) + 2)
            for off in range(1, span + 1):
                if ii + off in used:
                    continue
                rc2, so2, _, _ = bench(ii + off, "--print_kernel_info", "-i", "1", "-j", "0")
                kk, kprob = parse_listings_strict(so2)
                if (rc2 == 0 and not kprob and len(kk) == 1 and kk[0]["index"] == ii + off
                        and ident(kk[0]["name"]) == ident(want) and kk[0]["uid"]
                        and kernel_matches(kk[0]["kernel"], want)):
                    got = {"index": ii + off, "name": want, "uid": kk[0]["uid"],
                           "kernel": kk[0]["kernel"]}
                    break
            if got is None:
                m[f"{arm}_missing"] = f"expected edit not found at inc+1..inc+{span}"
                continue
            used.add(got["index"])
            arms[arm] = got
            m.update({f"{arm}_index": got["index"], f"{arm}_kernel": want,
                      f"{arm}_uid": got["uid"], f"{arm}_symbol": got["kernel"]})
        if len(arms) == 1 or (any(e == "sk3" for e, _ in edits) and "sk3" not in arms):
            refuse("invalid: an edit was not found by exact name")
            continue
        if len({r["uid"] for r in arms.values()}) != len(arms):
            refuse("invalid: two arms share a UID")
            continue
        # 2. did Stream-K run? (launch summary of every arm, in a call whose
        # single listing is the arm's index, name and UID)
        probed = {}
        for arm, rec in arms.items():
            env = dict(base_env or os.environ, TENSILE_DB="0x200000")
            rc, so, se, _ = bench(rec["index"], "--print_kernel_info", "-i", "1", "-j", "0", env=env)
            log.write(f"## summary {arm} rc={rc}\n{so}\n{se}\n")
            _, why = check_call(rc, so, rec, err=se, problem=problem)
            m[f"{arm}_probe_ok"] = int(not why)
            if why:
                m[f"{arm}_probe_why"] = why
            fields, sprob = parse_sk_summary_strict(se)
            probed[arm] = fields
            for k, v in fields.items():
                if k != "kernel":
                    m[f"{arm}_{k}"] = v
            m[f"{arm}_rc"] = rc
            if fields["n_summaries"] == 1 and "kernel" in fields:
                # the kernel the host actually launched for this index
                m[f"{arm}_launched"] = fields["kernel"]
                m[f"{arm}_launched_ok"] = int(fields["kernel"] == rec["kernel"])
            if arm != "inc":
                sprob = sprob + (summary_problems(fields) + dynamic_bytes_problems(fields, problem)
                                 if fields["n_summaries"] == 1 else ["no launch summary"])
                if fields.get("kernel") != rec["kernel"]:
                    sprob.append("launched kernel is not the listed one")
                m[f"{arm}_summary_ok"] = int(not sprob)
                if sprob:
                    m[f"{arm}_summary_why"] = "; ".join(sprob)[:300]
                fin = _int(m.get(f"{arm}_final"))
                m[f"{arm}_sk_ran"] = int(rc == 0 and not why and not sprob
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
            if rc == 2:
                m[f"{arm}_valid"] = "FAIL"
                continue
            if rc != 0:
                m[f"{arm}_valid"] = f"rc={rc}"
                continue
            _, why = check_call(rc, so, rec, err=se, problem=problem, validate=True,
                                summary=probed.get(arm, {}))
            m[f"{arm}_valid"] = "pass" if not why else f"invalid output ({why})"[:200]
        if a.no_time:
            m["status"] = "checked (see *_valid per arm)"
            log.close()
            print(cell, m["status"], {k: v for k, v in m.items() if k.endswith("_valid")},
                  flush=True)
            write_meta(out, meta_rows)
            continue
        # 4. time: size iters from a probe
        rc, so, se, _ = bench(ii, "-i", "20", "-j", "5", "--print_kernel_info")
        us, why = check_call(rc, so, arms["inc"], err=se, problem=problem,
                             summary=probed.get("inc", {}))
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
                u, why = check_call(rc, so, arms[arm], err=se, problem=problem,
                                    summary=probed.get(arm, {}))
                if u is None:
                    log.write(f"## time {arm} b{b} p{pos} rejected: {why}\n{so}\n{se}\n")
                    continue
                # the accepted slot, bound to this log (the reducer joins them)
                log.write(f"## time {arm} b{b} p{pos} ok index={arms[arm]['index']} "
                          f"uid={arms[arm]['uid']} us={u!r}\n")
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
