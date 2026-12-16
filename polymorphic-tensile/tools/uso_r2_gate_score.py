#!/usr/bin/env python3
# Usage: uso_r2_gate_score.py --mode row|col --uso 0|1 [--pred data/uso_r2_predictions_gfx1201.csv]
#                             [--dir ~/pt-data/uso-fp8-r2/gatepins] [--repeat 2] [--allow-legacy]
#                             [--csv-out FILE]
#
# Session uso-fp8-r2 (correction round). Scores the bitwise gate logs written by
# bench/gfx1201/uso_r2_gate_pins.sh on the 168 timed pins against the COMMITTED per-pin prediction
# (`axis_at_risk` in the predictions CSV, written before any gate ran):
#   uso=0: the clause along MODE breaks  <=>  axis_at_risk == MODE   (mapping drives MODE and S >= 2)
#   uso=1: the clause holds on every pin (stagger clamped to 0).
# FAILS CLOSED (exit 1) if any planned cell is missing or duplicated, the header pin / mode / uso
# disagree, a launch index differs from the pin, the number of SUMMARY / NONFINITE / ALGO records is
# not exactly 1 / --repeat / --repeat, any repeat refused or did not run, any output is non-finite, repeats disagree
# on the verdict or the whole-axis hash, or a SUMMARY lacks alpha=2^-10. --allow-legacy accepts logs
# whose header is the pre-correction "# pin=N" and whose SUMMARY carries no alpha= stamp (the column
# gate of e7bc8a9a68f, run by the alpha-2^-10 script); they are counted and reported as legacy.
import argparse, csv, os, re, sys
from collections import Counter

ALPHA = "0.0009765625"
ap = argparse.ArgumentParser()
ap.add_argument("--mode", required=True, choices=["row", "col"])
ap.add_argument("--uso", required=True, choices=["0", "1"])
here = os.path.dirname(os.path.abspath(__file__))
ap.add_argument("--pred", default=os.path.join(here, "..", "data", "uso_r2_predictions_gfx1201.csv"))
ap.add_argument("--dir", default=os.path.expanduser("~/pt-data/uso-fp8-r2/gatepins"))
ap.add_argument("--repeat", type=int, default=2)
ap.add_argument("--allow-legacy", action="store_true")
ap.add_argument("--csv-out")
a = ap.parse_args()

errors, rows, legacy = [], [], 0
plan = list(csv.DictReader(open(a.pred)))
keys = Counter((r["stratum"], r["shape"], r["tokens"]) for r in plan)
dups = [k for k, c in keys.items() if c != 1]
if len(plan) != 168 or dups:
    errors.append(f"plan has {len(plan)} rows, duplicate keys {dups}")

for r in plan:
    A, rest = r["stratum"].split("/"); B, D = rest.split("->")
    f = os.path.join(a.dir, f"gate_{a.mode}_uso{a.uso}_{A}_{B}_{D}_{r['shape']}_t{r['tokens']}.txt")
    tag = f"{r['stratum']} {r['shape']} t{r['tokens']} pin={r['pin']}"
    if not os.path.isfile(f):
        errors.append(f"missing log: {tag}"); continue
    lines = open(f).read().splitlines()
    hdr = lines[0] if lines else ""
    want = f"# pin={r['pin']} mode={a.mode} uso={a.uso} alpha={ALPHA} repeat={a.repeat}"
    is_legacy = hdr == f"# pin={r['pin']}"
    if hdr != want and not (a.allow_legacy and is_legacy):
        errors.append(f"bad header {hdr!r}: {tag}"); continue
    legacy += is_legacy
    summ = [l for l in lines if l.startswith("SUMMARY ")]
    nonf = [l for l in lines if l.startswith("NONFINITE ")]
    algo = [l for l in lines if l.startswith("ALGO ")]
    # the harness prints one NONFINITE + one ALGO record per repeat and ONE SUMMARY per process
    if not (len(summ) == 1 and len(nonf) == len(algo) == a.repeat):
        errors.append(f"records S/N/A={len(summ)}/{len(nonf)}/{len(algo)} != 1/{a.repeat}/{a.repeat}: {tag}"); continue
    bad = False
    for s in summ:
        kv = dict(t.split("=", 1) for t in s.split()[1:] if "=" in t)
        if kv.get("mode") != a.mode or kv.get("uso") != a.uso or kv.get("ran") != "1" or kv.get("refused") != "0":
            errors.append(f"SUMMARY fields {kv}: {tag}"); bad = True
        if kv.get("alpha") != ALPHA and not (is_legacy and "alpha" not in kv):
            errors.append(f"SUMMARY alpha {kv.get('alpha')}: {tag}"); bad = True
    for n in nonf:
        _, idx, cnt = n.split()
        if idx != r["pin"] or cnt != "0":
            errors.append(f"NONFINITE {idx} {cnt}: {tag}"); bad = True
    verdicts, hashes = set(), set()
    for l in algo:
        m = re.match(r"ALGO (\d+) .*first_diff=(-?\d+) hash=([0-9a-f]+) name=(\S+)", l)
        if not m or m.group(1) != r["pin"]:
            errors.append(f"ALGO index/format: {tag}"); bad = True; continue
        verdicts.add(m.group(2) == "-1"); hashes.add(m.group(3))
    if bad:
        continue
    if len(verdicts) != 1 or len(hashes) != 1:
        errors.append(f"repeats disagree (verdicts {verdicts}, {len(hashes)} hashes): {tag}"); continue
    uniform = verdicts.pop()
    pred_break = (a.uso == "0" and r["axis_at_risk"] == a.mode)
    rows.append(dict(stratum=r["stratum"], shape=r["shape"], tokens=r["tokens"], pin=r["pin"],
                     axis_at_risk=r["axis_at_risk"], s_now=r["s_now"], map_OFF=r["map_OFF"],
                     pred_break=int(pred_break), observed_break=int(not uniform),
                     legacy_header=int(is_legacy)))

if errors:
    print(f"FAIL: {len(errors)} errors (showing up to 20)")
    for e in errors[:20]:
        print("  " + e)
    sys.exit(1)

c = Counter((x["pred_break"], x["observed_break"]) for x in rows)
print(f"gate mode={a.mode} uso={a.uso} alpha={ALPHA} repeats={a.repeat}: {len(rows)}/168 scored, "
      f"0 non-finite, legacy-header logs {legacy}")
print(f"  predicted break   : observed break {c[(1,1)]:3d} | observed uniform {c[(1,0)]:3d}")
print(f"  predicted uniform : observed break {c[(0,1)]:3d} | observed uniform {c[(0,0)]:3d}")
agree = c[(1, 1)] + c[(0, 0)]
print(f"  agree {agree}/{len(rows)}")
for x in rows:
    if x["pred_break"] != x["observed_break"]:
        print(f"  MISMATCH {x}")
by = Counter((x["stratum"], x["observed_break"]) for x in rows)
for s in sorted({x["stratum"] for x in rows}):
    print(f"  {s:14s} break {by[(s,1)]:2d} uniform {by[(s,0)]:2d}")
if a.csv_out:
    with open(a.csv_out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
# Exit status follows the pre-declared falsifier (notes/uso-fp8-r2.md §6c, committed before the row
# run): a predicted-UNIFORM pin that breaks falsifies the structure (exit 1); a predicted break that
# stays uniform is a false positive of a sufficient condition (reported, exit 0).
print(f"  falsifying (predicted uniform, observed break): {c[(0, 1)]};  false positives: {c[(1, 0)]}")
sys.exit(1 if c[(0, 1)] else 0)
