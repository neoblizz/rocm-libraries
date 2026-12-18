#!/usr/bin/env python3
"""Usage: python3 -B tools/steer12/e1c_score.py --logs DIR [--rows-ref REF] [--parse-only] [--json OUT]

Independent E1c scorer, written by steering (S59, R185 rules). It does not import Track C's code. Inputs:
- rows and research labels from sweep12p's frozen files, read with `git show REF:...` (default origin/pt/codex-sweep12p):
  graph/codex-sweep12p/e1b-freeze.json (272 rows, S and T argv) and graph/codex-sweep12p/e1-sample.json ("observed"
  is the research percent change of T over S; the label is its sign, so a negative value is a research gain);
- raw hipblaslt-bench stdout per slot in DIR, named RRR-J-A.log (row index in frozen order, slot 0-9, arm S or T),
  as E1b archived them. A runner may use another layout only through an explicit manifest (not implemented here).

Per slot, the scorer reads the "[0]:" header and its value row and takes the "us" column (per-call mean, microseconds).
It also requires that the row's "--Solution index:" equals the argv's --solution_index, and that the splitK column equals
the argv's --splitk when one is given and is absent when none is given (the incumbent arm S). Any missing, unparsable or mismatching slot refuses the whole row.

Primary rule (R185): a row agrees iff all ten slots parse and sign(ln(median5(T)/median5(S))) equals the sign of the
research value. Exact ties and refusals disagree. The run passes iff agreements >= 255 of 272. Rows with no logs at all
count as refusals ("unrun"). Reported separately: agreement among research gains and among research losses; median
|ln_bench - ln_research| over complete rows. --parse-only prints parse coverage without any sign or agreement count.
"""
import argparse
import json
import math
import os
import statistics
import subprocess
import sys

FREEZE = "polymorphic-tensile/graph/codex-sweep12p/e1b-freeze.json"
SAMPLE = "polymorphic-tensile/graph/codex-sweep12p/e1-sample.json"
ORDER = ["S", "T"] * 5
PASS_AT = 255


def git_json(ref, path):
    return json.loads(subprocess.check_output(["git", "show", f"{ref}:{path}"]))


def flag(argv, name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default


def parse_slot(text):
    """Return (us, solution_index, splitk) from one bench stdout, or raise ValueError."""
    lines = text.splitlines()
    heads = [i for i, line in enumerate(lines) if line.startswith("[0]:")]
    if len(heads) != 1:
        raise ValueError(f"{len(heads)} header lines")
    i = heads[0]
    names = lines[i][len("[0]:"):].strip().split(",")
    j = i + 1
    while j < len(lines) and not lines[j].strip():
        j += 1
    if j >= len(lines):
        raise ValueError("no value row")
    values = lines[j].strip().split(",")
    if len(values) != len(names):
        raise ValueError(f"{len(values)} values for {len(names)} columns")
    row = dict(zip(names, values))
    us = float(row["us"])
    if not math.isfinite(us) or us <= 0:
        raise ValueError(f"bad us {us}")
    idx = [line.split(":", 1)[1].strip() for line in lines if line.strip().startswith("--Solution index:")]
    if len(idx) != 1:
        raise ValueError(f"{len(idx)} solution index lines")
    return us, int(idx[0]), (int(row["splitK"]) if "splitK" in row else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--logs", required=True)
    ap.add_argument("--rows-ref", default="origin/pt/codex-sweep12p")
    ap.add_argument("--parse-only", action="store_true")
    ap.add_argument("--json")
    args = ap.parse_args()
    rows = git_json(args.rows_ref, FREEZE)["rows"]
    labels = {r["case"]: r["observed"] for r in git_json(args.rows_ref, SAMPLE)["sample"]}
    out, parsed_slots, refusals = [], 0, {}
    for n, row in enumerate(rows):
        rec = {"row": n, "case": row["case"], "research_ln": math.log1p(labels[row["case"]] / 100.0)}
        times, reason = {"S": [], "T": []}, None
        paths = [os.path.join(args.logs, f"{n:03d}-{j}-{arm}.log") for j, arm in enumerate(ORDER)]
        if not any(os.path.exists(p) for p in paths):
            reason = "unrun"
        for j, (arm, path) in enumerate(zip(ORDER, paths)):
            if reason:
                break
            argv = row["flags"][arm]
            try:
                with open(path, encoding="utf-8", errors="strict") as fh:
                    us, index, splitk = parse_slot(fh.read())
            except (OSError, ValueError, KeyError, UnicodeDecodeError) as err:
                reason = f"slot {j} {arm}: {type(err).__name__}: {err}"
                break
            want = flag(argv, "--splitk")
            if index != int(flag(argv, "--solution_index")) or splitk != (int(want) if want is not None else None):
                reason = f"slot {j} {arm}: identity index {index} splitK {splitk}"
                break
            times[arm].append(us)
            parsed_slots += 1
        if reason:
            rec["refusal"] = reason
            key = reason.split(":")[0] if reason == "unrun" else reason.split(":", 2)[1].strip().split(" ")[0]
            refusals[key] = refusals.get(key, 0) + 1
        elif not args.parse_only:
            ln = math.log(statistics.median(times["T"]) / statistics.median(times["S"]))
            rec["bench_ln"] = ln
            rec["agree"] = ln != 0 and (ln > 0) == (rec["research_ln"] > 0)
        out.append(rec)
    complete = [r for r in out if "refusal" not in r]
    summary = {"rows": len(out), "complete": len(complete), "parsed_slots": parsed_slots, "refusals": refusals}
    if not args.parse_only:
        agree = sum(1 for r in complete if r["agree"])
        gains = [r for r in out if r["research_ln"] < 0]
        losses = [r for r in out if r["research_ln"] > 0]
        summary.update({
            "agree": agree, "pass_at": PASS_AT, "decision": "PASS" if agree >= PASS_AT else "FAIL",
            "gains": [sum(1 for r in gains if r.get("agree")), len(gains)],
            "losses": [sum(1 for r in losses if r.get("agree")), len(losses)],
            "median_abs_gap": statistics.median(abs(r["bench_ln"] - r["research_ln"]) for r in complete) if complete else None,
        })
    print(json.dumps(summary, sort_keys=True))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"summary": summary, "rows": out}, fh, sort_keys=True, indent=2)
            fh.write("\n")


if __name__ == "__main__":
    sys.exit(main())
