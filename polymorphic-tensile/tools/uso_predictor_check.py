#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: uso_predictor_check.py [--fp8-raw DIR] [--gate-logs DIR]   (CPU only, no GPU)

Self-test of `uso_predictor.py score` on real harness logs (pt/codex-review-2 round 3).

  * Format. The legacy N=32 f16 log (~/pt-data/uso-fp8/raw, no col0, 782 solutions x 1 repeat)
    must score 782 / MTn_min 16 / 168 predicted / 127 actual / 0 misses / 41 false positives,
    and score the same with a col0 field added to every record or to every other one. A real
    3-repeat col0 log of this session's gate (~/pt-data/uso-column-mode/gate_logs) must score the
    same with col0 removed. All eight legacy uso0 logs must be accepted.
  * Declared repeats. The 3-repeat log is accepted with --reps 3 and rejected with the default 1.
  * Completeness. 22 corruptions of the real logs must be rejected: exit 1, no table, no
    traceback, a REJECTED line. Five of them are impossible logs (pt/codex-review-2 round 15):
    3 distinct columns with the first difference at the last column (at most 2 are possible), a
    full 3-repeat block plus a launch refusal of the same index, a refusal with status 0, one
    solution refused twice, a solution refused by the support check that also ran.
  * Boundaries that must stay accepted with the same table: 2 distinct with the first difference
    at the last column (exactly the bound), and a launch refusal of a solution that did not run.
  * Late-only break. The last repeat of a uniform solution made non-uniform must be accepted and
    scored as one more actual break (a miss where the rule predicted uniform): every repeat is
    scored, not just the first.

Exit 0 iff every case behaves so (35 cases).
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SCORER = Path(__file__).resolve().parent / "uso_predictor.py"
ROW = re.compile(r"^(\S+/\S+->\S+)\s+(narrow|wide)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$",
                 re.M)
LEGACY = "thr_f16_f16_f16_wide_N32_uso0_TN_4096x4096.txt"
LEGACY_ROW = ("f16/f16->f16", "wide", "32", "782", "16", "168", "127", "0", "41")
UNIFORM = "llama3-70b-gateup_t128_s-1_base_col.log"     # 1 solution x 3 repeats, uniform
BREAKING = "llama3-70b-gateup_t512_s10555_base_col.log"  # 1 solution x 3 repeats, non-uniform
WIDE_TILE = "llama3-70b-gateup_t128_s10555_base_col.log"  # MT_N 256 >= N 128: predicted uniform


def thr_name(lines):
    """The scorer's file name for a gate log, from its own SUMMARY line."""
    s = dict(f.split("=", 1) for f in next(l for l in lines if l.startswith("SUMMARY")).split()[1:])
    a, b, d = s["dtype"].split("/")
    return f"thr_{a}_{b}_{d}_{s['fill']}_N{s['N']}_uso{s['uso']}_{s['layout']}_{s['M']}x{s['K']}.txt"


def algo_lines(lines):
    return [i for i, l in enumerate(lines) if l.startswith("ALGO ")]


def edit(lines, i, old, new):
    assert old in lines[i], (old, lines[i][:80])
    out = list(lines)
    out[i] = lines[i].replace(old, new, 1)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fp8-raw", default="~/pt-data/uso-fp8/raw")
    ap.add_argument("--gate-logs", default="~/pt-data/uso-column-mode/gate_logs")
    a = ap.parse_args()
    raw = Path(os.path.expanduser(a.fp8_raw))
    gate = Path(os.path.expanduser(a.gate_logs))
    legacy = (raw / LEGACY).read_text().splitlines()
    uniform = (gate / UNIFORM).read_text().splitlines()
    breaking = (gate / BREAKING).read_text().splitlines()
    wide_tile = (gate / WIDE_TILE).read_text().splitlines()
    failures = []

    with tempfile.TemporaryDirectory() as tmp:
        def run(label, target, extra):
            r = subprocess.run([sys.executable, "-B", str(SCORER), "score", "--raw-glob", str(target), *extra],
                               capture_output=True, text=True, timeout=300)
            return r, ROW.findall(r.stdout)

        def case(label, name, lines, want, *extra):
            """want: the table rows (accepted), or None (must be rejected)."""
            d = Path(tmp) / label
            d.mkdir()
            (d / name).write_text("".join(l + "\n" for l in lines))
            r, rows = run(label, d / name, extra)
            if want is None:
                ok = (r.returncode == 1 and not rows and "Traceback" not in r.stderr
                      and "REJECTED" in r.stderr)
                why = next((l for l in r.stderr.splitlines() if l.startswith("REJECTED")), "")
                why = why.split(": ", 1)[-1]
            else:
                ok = r.returncode == 0 and rows == want
                why = rows
            print(f"{'PASS' if ok else 'FAIL'} {label}: exit {r.returncode} {why}")
            if not ok:
                failures.append(label)
            return rows

        # Format: legacy, col0 on every record, col0 on every other record.
        col0 = lambda l: re.sub(r" hash=(\w{16}) name=", r" hash=\1 col0=\1 name=", l)
        case("legacy-782", LEGACY, legacy, [LEGACY_ROW])
        case("legacy+col0", LEGACY, [col0(l) for l in legacy], [LEGACY_ROW])
        every_other = set(algo_lines(legacy)[::2])
        case("legacy-mixed", LEGACY, [col0(l) if i in every_other else l for i, l in enumerate(legacy)],
             [LEGACY_ROW])
        r, rows = run("all-legacy", raw / "thr_*_uso0_*.txt", [])
        ok = r.returncode == 0 and len(rows) == 8 and tuple(LEGACY_ROW) in rows
        print(f"{'PASS' if ok else 'FAIL'} all-legacy: exit {r.returncode}, {len(rows)} cells accepted")
        if not ok:
            failures.append("all-legacy")

        # Declared repeats, and the col0 field removed from real 3-repeat logs.
        strip = lambda l: re.sub(r" col0=\w{16}", "", l)
        un, br = thr_name(uniform), thr_name(breaking)
        un_rows = run_rows(uniform, un, tmp, "--reps", "3")
        br_rows = run_rows(breaking, br, tmp, "--reps", "3")
        for label, rows, acts in (("gate-uniform", un_rows, "0"), ("gate-breaking", br_rows, "3")):
            ok = len(rows) == 1 and rows[0][3] == "3" and rows[0][6] == acts
            print(f"{'PASS' if ok else 'FAIL'} {label}: accepted with --reps 3, 3 records, "
                  f"{acts} actual breaks: {rows}")
            if not ok:
                failures.append(label)
        case("gate-uniform-no-col0", un, [strip(l) for l in uniform], un_rows, "--reps", "3")
        case("gate-breaking-no-col0", br, [strip(l) for l in breaking], br_rows, "--reps", "3")
        case("gate-undeclared-reps", br, breaking, None)

        # Completeness: corruptions of the real 3-repeat log (declared --reps 3).
        b = breaking
        idx = algo_lines(b)
        last = idx[-1]
        summary = next(i for i, l in enumerate(b) if l.startswith("SUMMARY"))
        solution = b[last].split()[1]
        extent = b[last].split()[4]
        head = re.search(r" \d+ of \d+ first_diff=-?\d+ ", b[last]).group(0)
        n = int(extent)
        corrupt = {
            "missing-last": b[:last] + b[last + 1:],
            "extra-repeat": b[:last + 1] + [b[last]] + b[last + 1:],
            "wrong-index": edit(b, last, f"ALGO {solution} ", f"ALGO {int(solution) + 1} "),
            "wrong-name": edit(b, last, " name=", " name=X"),
            "wrong-extent": edit(b, last, f" of {extent} ", f" of {int(extent) // 2} "),
            "bad-first-diff": edit(b, last, re.search(r"first_diff=\S+", b[last]).group(0), "first_diff=-1"),
            "bad-hash": edit(b, last, re.search(r"hash=\w+", b[last]).group(0), "hash=?"),
            "bad-syntax": b[:last] + ["ALGO noise"] + b[last:],
            "wrong-K": edit(b, summary, " K=8192 ", " K=8193 "),
            "wrong-summary": edit(b, summary, "uniform=0 nonuniform=1", "uniform=1 nonuniform=0"),
            "missing-summary": b[:summary] + b[summary + 1:],
            "extra-summary": b + [b[summary]],
            "record-after-summary": b[:last] + b[last + 1:] + [b[last]],
            # Impossible logs (pt/codex-review-2 round 15): columns 0..n-2 agree, so 3 distinct
            # cannot be; the harness stops a solution's repeats at a refused launch.
            "impossible-cardinality": edit(b, last, head, f" 3 of {n} first_diff={n - 1} "),
            "launch-also-refused": edit(b[:summary] + [f"ALGO_REFUSED {solution} launch_status=6"] + b[summary:],
                                        summary + 1, " refused=0", " refused=1"),
        }
        for label, lines in corrupt.items():
            case(label, br, lines, None, "--reps", "3")
        # The largest possible spread for that first difference stays accepted (still one break).
        case("cardinality-at-bound", br, edit(b, last, head, f" 2 of {n} first_diff={n - 1} "), br_rows,
             "--reps", "3")

        # Completeness: corruptions of the real multi-solution legacy log (1 repeat).
        lidx = algo_lines(legacy)
        refused = next(i for i, l in enumerate(legacy) if l.startswith("ALGO_REFUSED"))
        lsum = next(i for i, l in enumerate(legacy) if l.startswith("SUMMARY"))
        case("legacy-missing-solution", LEGACY, legacy[:lidx[-1]] + legacy[lidx[-1] + 1:], None)
        case("legacy-missing-refusal", LEGACY, legacy[:refused] + legacy[refused + 1:], None)
        case("legacy-split-block", LEGACY, legacy[:lsum] + [legacy[lidx[0]]] + legacy[lsum:], None)
        case("legacy-wrong-file-N", LEGACY.replace("_N32_", "_N64_"), legacy, None)
        # Refusals: a success status, the same solution refused twice (SUMMARY count kept true), a
        # refused solution that also ran. A launch refusal of a solution that never ran is valid.
        status = re.search(r" status=\d+$", legacy[refused]).group(0)
        ran = legacy[lidx[0]].split()[1]
        count = re.search(r" refused=(\d+)$", legacy[lsum])
        case("refused-success", LEGACY, edit(legacy, refused, status, " status=0"), None)
        case("refused-twice", LEGACY, edit(legacy[:refused + 1] + legacy[refused:], lsum + 1, count.group(0),
                                           f" refused={int(count.group(1)) + 1}"), None)
        case("refused-and-run", LEGACY, edit(legacy, refused, legacy[refused].split()[1] + " ", ran + " "), None)
        case("launch-refusal-accepted", LEGACY, edit(legacy, refused, status, " launch_status=6"), [LEGACY_ROW])

        # Late-only break: the last repeat of a uniform solution becomes non-uniform. On the s-1 log
        # (MT_N 64 < N 128) the rule predicts a break, so one false positive becomes an actual
        # break; on the s10555 log (MT_N 256 >= N 128) it predicts uniform, so the break is a miss.
        for label, lines in (("late-only-break (predicted)", uniform), ("late-only-break (a miss)", wide_tile)):
            name = thr_name(lines)
            rows = run_rows(lines, name, tmp, "--reps", "3")
            r0 = rows[0]
            if len(rows) != 1 or r0[6] != "0" or r0[3] != "3":
                print(f"FAIL {label}: the unedited log is not 3 uniform records: {rows}")
                failures.append(label)
                continue
            predicted = r0[5] == r0[3]  # one solution: every record has the same prediction
            want = [r0[:6] + ("1", str(int(r0[7]) + (not predicted)), str(int(r0[8]) - predicted))]
            i = algo_lines(lines)[-1]
            head = re.search(r" 1 of (\d+) first_diff=-1 hash=(\w)", lines[i])
            late = edit(lines, i, head.group(0),
                        f" 2 of {head.group(1)} first_diff=5 hash={'0' if head.group(2) != '0' else '1'}")
            case(label, name, late, want, "--reps", "3")

    print(f"{len(failures)} failed: {failures}" if failures else "all cases behave as required")
    return int(bool(failures))


def run_rows(lines, name, tmp, *extra):
    """Rows the scorer gives a log as it stands (the col0 comparisons need them first)."""
    d = Path(tempfile.mkdtemp(dir=tmp))
    (d / name).write_text("".join(l + "\n" for l in lines))
    r = subprocess.run([sys.executable, "-B", str(SCORER), "score", "--raw-glob", str(d / name), *extra],
                       capture_output=True, text=True, timeout=300)
    return ROW.findall(r.stdout) if r.returncode == 0 else ["rejected: " + r.stderr.strip()[-120:]]


if __name__ == "__main__":
    sys.exit(main())
