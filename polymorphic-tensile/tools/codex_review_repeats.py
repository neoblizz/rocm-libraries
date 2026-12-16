#!/usr/bin/env python3
"""Usage: codex_review_repeats.py TRUSTED_REV [--gate uso_col_optb_gate.csv] [--repeat-flag=--reps] [--boundaries]."""

import argparse
import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def extract(root, revision, name):
    path = root / Path(name).name
    path.write_bytes(subprocess.check_output(["git", "show", f"{revision}:polymorphic-tensile/{name}"]))
    return path


def run(script, *args):
    return subprocess.run(
        [sys.executable, "-B", script, *args], text=True, capture_output=True, cwd=script.parent, timeout=15
    )


def predictor(root, revision, repeat_flag, boundaries=False):
    script = extract(root, revision, "tools/uso_predictor.py")
    log = root / "thr_f16_f16_f16_wide_N32_uso0_TN_4096x4096.txt"
    header = "1 of 32 first_diff=-1 hash=e0ecec1cb2203143"
    legacy = f"ALGO 9884 {header} name=Cijk_MT64x64x32_MI16x16x1_SN"
    modern = legacy.replace(" name=", " col0=1234567890abcdef name=")
    second = modern.replace("9884", "9885").replace("MT64", "MT128")
    miss = second.replace("1 of 32 first_diff=-1 hash=e0", "2 of 32 first_diff=16 hash=ab")
    summary = (
        "SUMMARY mode=col dtype=f16/f16/f16 layout=TN uso=0 fill=wide M=4096 K=4096 N=32 "
        "ran=2 uniform=2 nonuniform=0 refused=0"
    )
    complete = [modern] * 3 + [second] * 3

    def check(label, rows, tail=summary, *, reps=3, misses=None):
        log.write_text("\n".join([*rows, tail]) + "\n")
        result = run(script, "score", "--raw-glob", log, *([repeat_flag, str(reps)] if repeat_flag else []))
        table = re.findall(r"^f16/f16->f16\s+wide\s+32\s+(\d+)\s+64\s+0\s+(\d+)\s+(\d+)\s+0\s*$",
                           result.stdout, re.MULTILINE)
        if misses is None:
            passed = result.returncode != 0 and not table and "Traceback" not in result.stderr
        else:
            passed = result.returncode == 0 and table == [(str(2 * reps), str(misses), str(misses))]
        print(f"{'PASS' if passed else 'FAIL'} score {label}: rc={result.returncode} counts={table}")
        return not passed

    if boundaries:
        refused = summary.replace('refused=0', 'refused=1')
        impossible = miss.replace('2 of 32 first_diff=16', '4 of 32 first_diff=31')
        return sum([
            check('clean', complete, misses=0),
            check('impossible-cardinality', complete[:-1] + [impossible]),
            check('launch-also-refused', complete + ['ALGO_REFUSED 9885 launch_status=6'], refused),
            check('refused-success', complete + ['ALGO_REFUSED 9886 status=0'], refused),
        ])

    return sum([
        check("legacy", [legacy, second.replace(" col0=1234567890abcdef", "")], reps=1, misses=0),
        check("new", complete, misses=0),
        check("mixed", [legacy] * 3 + [second] * 3, misses=0),
        check("late-miss", complete[:-1] + [miss], misses=1),
        check("missing-last", complete[:-1]),
        check("missing-index", complete[:3]),
        check("extra-repeat", complete + [second]),
        check("wrong-index", complete[:-1] + [second.replace("9885", "9886")]),
        check("wrong-name", complete[:-1] + [second.replace("MT128", "MT256")]),
        check("wrong-extent", complete[:-1] + [second.replace("of 32", "of 64")]),
        check("bad-first-diff", complete[:-1] + [second.replace("diff=-1", "diff=16")]),
        check("bad-hash", complete[:-1] + [second.replace("e0ecec1cb2203143", "?")]),
        check("bad-syntax", complete[:-1] + ["ALGO noise"]),
        check("wrong-K", complete, summary.replace("K=4096", "K=4100")),
        check("wrong-summary", complete, summary.replace("uniform=2 nonuniform=0", "uniform=1 nonuniform=1")),
        check("missing-summary", complete, ""),
        check("extra-summary", complete + [summary]),
    ])


def boundary_cases(rows):
    named = 'llama3-8b-down:128:729,qwen2.5-7b-down:128:729'
    moved = [dict(row, solution_index='730', algo='730') if row['shape'].startswith('qwen') else row for row in rows]
    yield 'named', rows, named, True
    yield 'count-only-substitution', moved, '2', True
    yield 'named-substitution', moved, named, False

    def target(row):
        return row['shape'].startswith('qwen') and row['arm'] == 'b16' and row['clause'] == 'row'

    for field, value in [('K', '18943'), ('of', '128'), ('first_diff', '1'), ('hash', 'failed'), ('col0', ''),
                         ('kernel', 'stale')]:
        mutated = [dict(row, **{field: value}) if target(row) else row for row in rows]
        if sum(one != two for one, two in zip(mutated, rows, strict=True)) != 3:
            raise ValueError(f'wrong source triple: {field}')
        yield f'bad-{field}', mutated, named, False
    failure = next(row.copy() for row in rows if target(row))
    failure.update({key: '' for key in ('algo', 'distinct', 'of', 'first_diff', 'hash', 'col0')})
    failure.update(rep='0', kernel='NO_RUN refused=1')
    yield 'also-refused', rows + [failure], named, False


def gate(root, revision, path, boundaries=False):
    script = extract(root, revision, "bench/gfx1201/uso_col_report.py")
    with path.open() as source:
        rows = list(csv.DictReader(source))
    if len(rows) != 60 or {row["shape"] for row in rows} != {"llama3-8b-down", "qwen2.5-7b-down"}:
        raise ValueError("expected original two-cell 60-row option B evidence")
    failures = 0
    cases = boundary_cases(rows) if boundaries else [
        ('full', rows, '2', True), ('lost-cell', [row for row in rows if row['shape'].startswith('llama')], '2', False)
    ]
    for label, records, cells, valid in cases:
        fixture = root / "gate.csv"
        with fixture.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(records)
        out = root / f"{label}.csv"
        result = run(script, "gate", fixture, "--expect-cells", cells, "--expect-arms", "base,uso1,b4,b8,b16", "--out", out)
        summary = []
        if out.exists():
            with out.open() as stream:
                summary = list(csv.DictReader(stream))
        count = sum(record["complete"] == "1" for record in summary)
        verdicts = ['/'.join(record[key] for key in ('complete', 'uniform_all_reps', 'run_to_run_identical'))
                    for record in summary if record['shape'].startswith('qwen') and record['arm'] == 'b16'
                    and record['clause'] == 'row']
        if valid:
            passed = result.returncode == 0 and count == len(summary) == 20
        else:
            passed = result.returncode != 0 and 'Traceback' not in result.stderr and '1/1/1' not in verdicts
        print(f"{'PASS' if passed else 'FAIL'} gate {label}: rc={result.returncode} complete={count}/{len(summary)}",
              'Qwen b16 row', verdicts)
        failures += not passed
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    parser.add_argument("--repeat-flag", help="scorer option for the planned number of repeats, if supported")
    parser.add_argument("--gate", type=Path)
    parser.add_argument('--boundaries', action='store_true', help='Additional fixed-size integrity probes')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        failures = predictor(root, args.revision, args.repeat_flag, args.boundaries)
        if args.gate:
            failures += gate(root, args.revision, args.gate, args.boundaries)
    print(f"{failures} failed checks")
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
