#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: uso_col_tools_mutation_test.py [--gate-csv CSV] [--report PY] [--predictor PY]   (CPU only)

Mutation test of the fail-closed evidence checks (pt/codex-review-2 rounds 15 and 17) in
bench/gfx1201/uso_col_report.py (`gate`, `ab`) and tools/uso_predictor.py (`score`).
Every damaged or impossible input must be rejected without a traceback; every control must pass.

  gate  Fixtures from the archived option B gate CSV (default
        ~/pt-data/uso-column-mode/uso_col_optb_gate.csv: 2 cells x base,uso1,b4,b8,b16 x row/col x
        3 repeats); the damaged triple is qwen2.5-7b-down b16 row unless named. Reviewer's
        boundary mutations (all three records): K, of, first_diff, hash, col0, kernel, a NO_RUN
        record next to the launches (exit 1, triple 0/0/0) and a named substitution (exit 2). Extra:
        N_out, the col clause's extent, distinct > of, first_diff = of, an impossible spread,
        non-integer fields, a key that cannot be read (exit 2), digest format, a consistent but
        nameless kernel, a kernel that differs only in its tail, a heuristic cell whose algo
        changes between clauses, malformed and duplicate NO_RUN records, ragged records, an arm
        without an expected mode whose uso changes between clauses or repeats of one cell, a
        missing column. Controls (exit 0): count and named declarations, a consistent
        substitution under a count declaration (documented limit of a count), no col0 column,
        the largest possible spread for a first difference, an arm without an expected mode
        (also with another uso in another cell).
  ab    Synthetic blocks like tools/codex_review_slots.py (base col uso1 uso1 col base nA nB, col
        5% faster). Reviewer's eight malformed blocks (one or three col slots, swapped slots,
        negative cv, minimum above the mean, negative minimum, wrong arm, wrong K in one slot) and
        more (missing, swapped or extra null slots, a duplicated block, partial or non-finite
        timing, zero mean, dtype / N_out / index changes in one slot, non-integer keys, a timed slot
        without status, a ragged record, a block whose arm list differs from the file's, reps of
        one cell with different K, a missing column) must exit 1 with no strict row, nothing
        written and the block listed. Controls: the valid block (exit 0, one strict row, col -5%),
        noisy status and cv 0.21 (exit 0, kept by SLOT only), failed slots written empty or '-'
        (no value, as before), the pin schedule with --arms col,map0,uso1, the option B schedule
        with --ref uso1.
  score Synthetic logs like tools/codex_review_repeats.py: 4 distinct with the first difference at
        31 of 32, a full block plus a launch refusal of the same index, status=0 and
        launch_status=0 refusals, a solution refused twice, a solution refused by the support
        check that also ran, a partial block ended by a launch refusal: exit 1, no table. Controls:
        the clean log, 2 distinct at 31 of 32 (exactly the bound), a launch refusal of a solution
        that never ran.

Exit 0 iff every case behaves so.
"""

import argparse
import csv
import io
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMED = "llama3-8b-down:128:729,qwen2.5-7b-down:128:729"
ARMS = "base,uso1,b4,b8,b16"


def csv_text(rows, header):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=header, lineterminator="\n")
    w.writeheader()
    w.writerows({k: r.get(k, "") for k in header} for r in rows)
    return buf.getvalue()


def run(tool, *args):
    return subprocess.run([sys.executable, "-B", str(tool), *map(str, args)], capture_output=True, text=True,
                          timeout=120)


class Results:
    def __init__(self):
        self.failed, self.count = [], 0

    def report(self, group, label, ok, detail):
        self.count += 1
        print(f"{'PASS' if ok else 'FAIL'} {group} {label}: {detail}")
        if not ok:
            self.failed.append(f"{group} {label}")


# ---- gate ---------------------------------------------------------------------------------------

def triple(shape, arm, clause):
    return lambda r: r["shape"].startswith(shape) and r["arm"] == arm and r["clause"] == clause


TARGET = triple("qwen", "b16", "row")
QWEN_B16_COL = triple("qwen", "b16", "col")


def gate_cases(rows, header):
    """(label, csv text, --expect-cells, --expect-arms, want). want: ('pass', target verdict),
    ('fail', [triples that must score 0/0/0]) or ('reject',)."""
    def edit(pred, **kv):
        return [dict(r, **kv) if pred(r) else r for r in rows]

    def last(pred):
        return lambda r: pred(r) and r["rep"] == "3"

    text = lambda rs, h=header: csv_text(rs, h)
    of = next(r for r in rows if TARGET(r))["of"]
    norun = dict(next(r for r in rows if TARGET(r)), rep="0", kernel="NO_RUN refused=1",
                 **{f: "" for f in ("algo", "distinct", "of", "first_diff", "hash", "col0")})
    fail = ("fail", [TARGET])
    # Controls.
    yield "original, count declaration", text(rows), "2", ARMS, ("pass", "1/1/1")
    yield "original, named declaration", text(rows), NAMED, ARMS, ("pass", "1/1/1")
    yield ("consistent substitution, count declaration (a count cannot see it)",
           text(edit(lambda r: r["shape"].startswith("qwen"), solution_index="730", algo="730")), "2", ARMS,
           ("pass", "1/1/1"))
    yield "no col0 column", text(rows, [h for h in header if h != "col0"]), "2", ARMS, ("pass", "1/1/1")
    yield ("2 distinct, first_diff of-1 (the bound)", text(edit(TARGET, distinct="2", first_diff=str(int(of) - 1))),
           "2", ARMS, ("pass", "1/0/1"))
    # pt/codex-review-2 round 15, as tools/codex_review_repeats.py --boundaries applies them.
    yield ("named substitution", text(edit(lambda r: r["shape"].startswith("qwen"), solution_index="730",
                                           algo="730")), NAMED, ARMS, ("reject",))
    for field, value in (("K", "18943"), ("of", "128"), ("first_diff", "1"), ("hash", "failed"), ("col0", ""),
                         ("kernel", "stale")):
        yield f"round 15 bad-{field}", text(edit(TARGET, **{field: value})), NAMED, ARMS, fail
    yield "round 15 also-refused", text(rows + [norun]), NAMED, ARMS, fail
    # More damage to one record (rep 3) or one triple.
    yield "N_out 3584 -> 3585 in one record", text(edit(last(TARGET), N_out="3585")), "2", ARMS, fail
    yield "col clause of = N_out", text(edit(QWEN_B16_COL, of="3584")), "2", ARMS, ("fail", [QWEN_B16_COL])
    yield "distinct > of", text(edit(last(TARGET), distinct=str(int(of) + 1), first_diff="1")), "2", ARMS, fail
    yield "first_diff = of", text(edit(last(TARGET), distinct="2", first_diff=of)), "2", ARMS, fail
    yield ("3 distinct, first_diff of-1 (impossible)", text(edit(last(TARGET), distinct="3",
                                                                 first_diff=str(int(of) - 1))), "2", ARMS, fail)
    yield "distinct 'x'", text(edit(last(TARGET), distinct="x")), "2", ARMS, fail
    yield "rep 'x'", text(edit(last(TARGET), rep="x")), "2", ARMS, fail
    yield "algo ''", text(edit(last(TARGET), algo="")), "2", ARMS, fail
    yield "tokens 'abc' in one record", text(edit(last(TARGET), tokens="abc")), "2", ARMS, ("reject",)
    yield "empty shape in one record", text(edit(last(TARGET), shape="")), "2", ARMS, ("reject",)
    yield "upper-case hash", text(edit(last(TARGET), hash=next(r for r in rows if TARGET(r))["hash"].upper())), \
        "2", ARMS, fail
    yield "15-digit col0", text(edit(last(TARGET), col0="0123456789abcde")), "2", ARMS, fail
    yield ("kernel 'stale' on both clauses of the (cell, arm)",
           text(edit(lambda r: r["shape"].startswith("qwen") and r["arm"] == "b16", kernel="stale")), "2", ARMS,
           ("fail", [TARGET, QWEN_B16_COL]))
    yield ("kernel differs only in its tail (row clause)",
           text([dict(r, kernel=r["kernel"][:-1] + "9") if TARGET(r) else r for r in rows]), "2", ARMS,
           ("fail", [TARGET, QWEN_B16_COL]))
    heur = [dict(r, solution_index="-1") if r["shape"].startswith("qwen") else r for r in rows]
    yield ("heuristic cell, row clause ran another algo",
           text([dict(r, algo="730") if TARGET(r) else r for r in heur]), "2", ARMS, ("fail", [TARGET, QWEN_B16_COL]))
    yield ("NO_RUN record with a hash, no launch", text([r for r in rows if not TARGET(r)] + [dict(norun, hash="0" * 16)]),
           "2", ARMS, fail)
    yield "two NO_RUN records, no launch", text([r for r in rows if not TARGET(r)] + [norun, norun]), "2", ARMS, fail
    yield "a NO_RUN record alone (incomplete)", text([r for r in rows if not TARGET(r)] + [norun]), "2", ARMS, fail
    lines = text(rows).splitlines(True)
    i = 1 + next(n for n, r in enumerate(rows) if last(TARGET)(r))
    yield "record with an extra field", "".join(lines[:i] + [lines[i].rstrip("\n") + ",x\n"] + lines[i + 1:]), \
        "2", ARMS, fail
    yield "record without its last field", "".join(lines[:i] + [lines[i].rsplit(",", 1)[0] + "\n"] + lines[i + 1:]), \
        "2", ARMS, fail
    renamed = [dict(r, arm="x16") if r["arm"] == "b16" else r for r in rows]
    yield "arm without an expected mode (control)", text(renamed), "2", "base,uso1,b4,b8,x16", ("pass", None)
    yield ("arm without an expected mode, uso changes between clauses",
           text([dict(r, uso="0") if triple("qwen", "x16", "row")(r) else r for r in renamed]), "2",
           "base,uso1,b4,b8,x16", ("fail", [triple("qwen", "x16", "row"), triple("qwen", "x16", "col")]))
    yield ("arm without an expected mode, uso changes in one repeat",
           text([dict(r, uso="0") if triple("qwen", "x16", "row")(r) and r["rep"] == "3" else r for r in renamed]),
           "2", "base,uso1,b4,b8,x16", ("fail", [triple("qwen", "x16", "row")]))
    yield ("arm without an expected mode, another uso in another cell (allowed per cell)",
           text([dict(r, uso="0") if r["shape"].startswith("qwen") and r["arm"] == "x16" else r for r in renamed]),
           "2", "base,uso1,b4,b8,x16", ("pass", None))
    yield "no kernel column", text(rows, [h for h in header if h != "kernel"]), "2", ARMS, ("reject",)


def run_gate(res, report, tmp, rows, header):
    for n, (label, body, cells, arms, want) in enumerate(gate_cases(rows, header)):
        src, out = tmp / f"gate{n}.csv", tmp / f"gate{n}.sum.csv"
        src.write_text(body)
        r = run(report, "gate", src, "--expect-cells", cells, "--expect-arms", arms, "--out", out)
        summary = list(csv.DictReader(open(out))) if out.exists() else []
        verdict = lambda pred: ["/".join(s[k] for k in ("complete", "uniform_all_reps", "run_to_run_identical"))
                                for s in summary if pred(s)]
        crash = "Traceback" in r.stdout + r.stderr
        if want[0] == "pass":
            ok = (r.returncode == 0 and len(summary) == 20 and all(s["complete"] == "1" for s in summary)
                  and (want[1] is None or verdict(TARGET) == [want[1]]))
            detail = f"exit {r.returncode}, {sum(s['complete'] == '1' for s in summary)}/{len(summary)} complete"
        elif want[0] == "fail":
            got = [verdict(p) for p in want[1]]
            ok = r.returncode == 1 and len(summary) == 20 and all(v == ["0/0/0"] for v in got)
            detail = f"exit {r.returncode}, damaged triple(s) {got}"
        else:
            ok = r.returncode == 2 and not out.exists()
            detail = f"exit {r.returncode}, {'summary written' if out.exists() else 'nothing written'}"
        why = next((l.split(": ", 1)[-1] for l in r.stdout.splitlines() if l.startswith(("INVALID", "REJECTED"))), "")
        res.report("gate", label, ok and not crash, detail + (", TRACEBACK" if crash else "")
                   + (f" -- {why[:110]}" if why else ""))


# ---- ab -----------------------------------------------------------------------------------------

AB_HEADER = ["shape", "K", "N_out", "tokens", "solution_index", "dtype", "rep", "slot", "arm", "mean_us", "min_us",
             "cv", "status"]
TIMES = {"base": 100, "col": 95, "uso1": 120, "map0": 96, "b4": 110, "nA": 100, "nB": 101}
HEUR = ["base", "col", "uso1", "uso1", "col", "base", "nA", "nB"]


def block(slots=HEUR, rep=1, shape="llama3-8b-q", **kv):
    return [dict(dict(shape=shape, K="4096", N_out="4096", tokens="128", solution_index="-1", dtype="f16_r",
                      rep=str(rep), slot=s, arm="base" if s in ("nA", "nB") else s, mean_us=str(TIMES[s]),
                      min_us=str(TIMES[s] - 1), cv="0.01", status="converged"), **kv) for s in slots]


def ab_cases():
    """(label, csv text, extra args, want). want: ('strict', column, pct) one strict rep-cell with that
    delta; ('slot',) kept by SLOT only; ('malformed', n, m blocks[, text on stdout]); ('rejected',)."""
    b = block()
    text = lambda rs, h=AB_HEADER: csv_text(rs, h)
    one = lambda i, **kv: b[:i] + [dict(b[i], **kv)] + b[i + 1:]
    yield "valid", text(b), [], ("strict", "col", -5.0)
    yield "status=noisy (ineligible)", text(one(4, status="noisy")), [], ("slot",)
    yield "cv=0.21 (ineligible)", text(one(4, cv="0.21")), [], ("slot",)
    yield "failed slot, empty fields", text(one(4, mean_us="", min_us="", cv="", status="")), [], ("slot",)
    yield "failed slot, '-' fields", text(one(4, mean_us="-", min_us="-", cv="-", status="-")), [], ("slot",)
    pin = ["base", "col", "uso1", "map0", "map0", "uso1", "col", "base", "nA", "nB"]
    yield "pin schedule, --arms col,map0,uso1", text(block(pin)), ["--arms", "col,map0,uso1"], ("strict", "map0", -4.0)
    optb = ["base", "uso1", "b4", "b4", "uso1", "base", "nA", "nB"]
    yield ("option B schedule, --ref uso1 --arms b4", text(block(optb)), ["--ref", "uso1", "--arms", "b4"],
           ("strict", "b4", round(100 * (110 - 120) / 120, 3)))
    # pt/codex-review-2 round 17 (tools/codex_review_slots.py).
    yield "single col slot", text(b[:4] + b[5:]), [], ("malformed", 1, 1)
    yield "extra col slot", text(b[:5] + b[4:]), [], ("malformed", 1, 1)
    yield "swapped slots", text(b[:3] + [b[4], b[3]] + b[5:]), [], ("malformed", 1, 1)
    for field, value in (("cv", "-0.01"), ("min_us", "200"), ("min_us", "-1"), ("arm", "base"), ("K", "2048")):
        yield f"{field}={value}", text(one(4, **{field: value})), [], ("malformed", 1, 1)
    # More.
    yield "nB missing", text(b[:-1]), [], ("malformed", 1, 1)
    yield "nA, nB swapped", text(b[:6] + [b[7], b[6]]), [], ("malformed", 1, 1)
    yield "closing base missing", text(b[:5] + b[6:]), [], ("malformed", 1, 1)
    yield "block duplicated", text(b + b), [], ("malformed", 1, 1)
    yield "partial timing (cv empty)", text(one(4, cv="")), [], ("malformed", 1, 1)
    yield "mean_us nan", text(one(4, mean_us="nan")), [], ("malformed", 1, 1)
    yield "mean_us 0", text(one(4, mean_us="0", min_us="0")), [], ("malformed", 1, 1)
    yield "cv inf", text(one(4, cv="inf")), [], ("malformed", 1, 1)
    yield "timed slot without status", text(one(4, status="-")), [], ("malformed", 1, 1)
    yield "dtype changes in one slot", text(one(4, dtype="bf16_r")), [], ("malformed", 1, 1)
    yield "N_out changes in one slot", text(one(4, N_out="4097")), [], ("malformed", 1, 1)
    yield "solution_index changes in one slot (splits the block)", text(one(4, solution_index="10660")), [], \
        ("malformed", 2, 2)
    yield "tokens 'abc' in one slot", text(one(4, tokens="abc")), [], ("malformed", 2, 2)
    yield "rep 'x' in every slot", text(block(rep="x")), [], ("malformed", 1, 1)
    lines = text(b).splitlines(True)
    yield "record with an extra field", "".join(lines[:5] + [lines[5].rstrip("\n") + ",x\n"] + lines[6:]), [], \
        ("malformed", 1, 1)
    yield ("one rep of three follows another arm list",
           text(block(rep=1) + block(rep=2) + block(["base", "uso1", "col", "col", "uso1", "base", "nA", "nB"], rep=3)),
           [], ("malformed", 1, 3))
    yield "two reps of a cell with different K", text(block(rep=1) + block(rep=2, K="2048")), [], ("malformed", 2, 2)
    yield ("one rep of three with another K", text(block(rep=1) + block(rep=2) + block(rep=3, K="2048")), [],
           ("malformed", 1, 3))
    # The valid cell is still reduced on stdout (diagnostic), but no summary is written.
    yield ("valid cell next to a malformed one", text(b + [dict(r, shape="llama3-8b-kv") for r in one(4, cv="-0.01")]),
           [], ("malformed", 1, 2, "1 of 2 rep-cells retained"))
    yield "no status column", text(b, AB_HEADER[:-1]), [], ("rejected",)
    # No timed null pair anywhere: no A/A floor, so nothing may be summarised (was a traceback).
    yield ("nA failed in every block (no floor)",
           text(one(6, mean_us="", min_us="", cv="", status="")), [], ("nofloor",))
    yield ("nA failed in one of two reps (floor from the other)",
           text(one(6, mean_us="", min_us="", cv="", status="") + block(rep=2)), [], ("slots", 2))


def run_ab(res, report, tmp):
    for n, (label, body, extra, want) in enumerate(ab_cases()):
        src, out = tmp / f"ab{n}.csv", tmp / f"ab{n}.out.csv"
        src.write_text(body)
        r = run(report, "ab", src, "--out", out, *extra)
        recs = list(csv.DictReader(open(out))) if out.exists() else []
        strict = [x for x in recs if x["strict"] == "1"]
        crash = "Traceback" in r.stdout + r.stderr
        m = re.search(r"MALFORMED: (\d+) of (\d+)", r.stderr)
        if want[0] == "strict":
            ok = (r.returncode == 0 and len(recs) == len(strict) == 1
                  and float(strict[0][f"{want[1]}_mean_pct"]) == want[2] and not m)
        elif want[0] == "slot":
            ok = r.returncode == 0 and len(recs) == 1 and not strict and not m
        elif want[0] == "malformed":
            ok = (r.returncode == 1 and not out.exists() and m is not None
                  and (int(m.group(1)), int(m.group(2))) == want[1:3] and (len(want) < 4 or want[3] in r.stdout))
        elif want[0] == "nofloor":
            ok = r.returncode == 1 and not out.exists() and "NO_FLOOR" in r.stderr and not m
        elif want[0] == "slots":
            ok = r.returncode == 0 and len(recs) == want[1] and not m
        else:
            ok = r.returncode == 1 and not out.exists() and "REJECTED" in r.stderr
        detail = (f"exit {r.returncode}, {len(recs)} rep-cell(s) written, {len(strict)} strict"
                  + (f", malformed {m.group(1)}/{m.group(2)}" if m else ""))
        why = next((l.strip() for l in r.stderr.splitlines()[1:2]), "") if m else ""
        res.report("ab", label, ok and not crash, detail + (", TRACEBACK" if crash else "")
                   + (f" -- {why[:100]}" if why else ""))


# ---- score --------------------------------------------------------------------------------------

LOG = "thr_f16_f16_f16_wide_N32_uso0_TN_4096x4096.txt"
FIRST = "ALGO 9884 1 of 32 first_diff=-1 hash=e0ecec1cb2203143 col0=1234567890abcdef name=Cijk_MT64x64x32_MI16x16x1_SN"
SECOND = FIRST.replace("9884", "9885").replace("MT64", "MT128")
SUMMARY = ("SUMMARY mode=col dtype=f16/f16/f16 layout=TN uso=0 fill=wide M=4096 K=4096 N=32 "
           "ran=2 uniform=2 nonuniform=0 refused=0")
TABLE = re.compile(r"^f16/f16->f16\s+wide\s+32\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$", re.M)


def score_cases():
    """(label, lines, want): want is the table row (records, MTn_min, pred, act, miss, false+) or None."""
    full = [FIRST] * 3 + [SECOND] * 3
    refused = lambda n=1: SUMMARY.replace("refused=0", f"refused={n}")
    spread = lambda d, j: SECOND.replace("1 of 32 first_diff=-1 hash=e0", f"{d} of 32 first_diff={j} hash=ab")
    yield "clean", full + [SUMMARY], ("6", "64", "0", "0", "0", "0")
    yield "2 distinct, first_diff 31 of 32 (the bound)", full[:-1] + [spread(2, 31), SUMMARY], ("6", "64", "0", "1", "1",
                                                                                                "0")
    yield "launch refusal of a solution that never ran", full + ["ALGO_REFUSED 9886 launch_status=6", refused()], \
        ("6", "64", "0", "0", "0", "0")
    yield "4 distinct, first_diff 31 of 32 (round 15)", full[:-1] + [spread(4, 31), SUMMARY], None
    yield "3 distinct, first_diff 31 of 32", full[:-1] + [spread(3, 31), SUMMARY], None
    yield "full block and a launch refusal (round 15)", full + ["ALGO_REFUSED 9885 launch_status=6", refused()], None
    yield "refusal with status=0 (round 15)", full + ["ALGO_REFUSED 9886 status=0", refused()], None
    yield "refusal with launch_status=0", full + ["ALGO_REFUSED 9886 launch_status=0", refused()], None
    yield "solution refused twice", full + ["ALGO_REFUSED 9886 status=3"] * 2 + [refused(2)], None
    yield "support-check refusal of a solution that ran", full + ["ALGO_REFUSED 9884 status=3", refused()], None
    yield ("2 repeats ended by a launch refusal", full[:-1] + ["ALGO_REFUSED 9885 launch_status=6", refused()],
           None)


def run_score(res, predictor, tmp):
    for n, (label, lines, want) in enumerate(score_cases()):
        d = tmp / f"score{n}"
        d.mkdir()
        (d / LOG).write_text("\n".join(lines) + "\n")
        r = run(predictor, "score", "--raw-glob", d / LOG, "--reps", "3")
        rows = TABLE.findall(r.stdout)
        crash = "Traceback" in r.stdout + r.stderr
        if want is None:
            ok = r.returncode == 1 and not rows and "REJECTED" in r.stderr
            why = next((l.split(": ", 1)[-1] for l in r.stderr.splitlines() if l.startswith("REJECTED")), "")
        else:
            ok = r.returncode == 0 and rows == [want]
            why = ""
        res.report("score", label, ok and not crash, f"exit {r.returncode}, table {rows}"
                   + (", TRACEBACK" if crash else "") + (f" -- {why[:100]}" if why else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gate-csv", default="~/pt-data/uso-column-mode/uso_col_optb_gate.csv")
    ap.add_argument("--report", default=str(HERE.parent / "bench" / "gfx1201" / "uso_col_report.py"))
    ap.add_argument("--predictor", default=str(HERE / "uso_predictor.py"))
    a = ap.parse_args()
    gate_csv = Path(os.path.expanduser(a.gate_csv))
    with open(gate_csv) as f:
        reader = csv.DictReader(f)
        header, rows = list(reader.fieldnames), list(reader)
    if len(rows) != 60 or {r["shape"] for r in rows} != {"llama3-8b-down", "qwen2.5-7b-down"}:
        sys.exit(f"{gate_csv}: expected the archived 60-record, two-cell option B gate CSV")
    res = Results()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        run_gate(res, Path(a.report), tmp, rows, header)
        run_ab(res, Path(a.report), tmp)
        run_score(res, Path(a.predictor), tmp)
    print(f"{res.count} cases, {len(res.failed)} failed" + (f": {res.failed}" if res.failed else ""))
    return int(bool(res.failed))


if __name__ == "__main__":
    sys.exit(main())
