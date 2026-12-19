#!/usr/bin/env python3
"""Exposed arm comparison on revealed Slurm sweep rows (descriptive only): median |ln(T/S) error| per frozen price arm,
by GA mode and edit direction, pooled and per batch. Usage, from polymorphic-tensile/: python3 -B tools/steer12/arm_cells.py
Reads graph/codex-sweep12s/sNN-prices.json:rows and sNN-labels.jsonl for every revealed batch S01-S04."""
import json, subprocess, statistics as st, math, collections
def show(ref, path):
    return subprocess.run(["git", "show", f"{ref}:polymorphic-tensile/{path}"], capture_output=True, text=True, check=True).stdout
ref = "origin/pt/codex-sweep12s"; rows = []
for n in range(1, 5):
    base = f"graph/codex-sweep12s/s{n:02d}"
    try:
        pr = json.loads(show(ref, base + "-prices.json"))["rows"]; labs = show(ref, base + "-labels.jsonl").splitlines()
    except subprocess.CalledProcessError:
        continue
    for line in labs:
        l = json.loads(line); p = pr[l["case"]]
        rows.append(dict(batch=n, ga=l.get("ga"), nat=l.get("natural"), obs=l["observed"], res=l["resolved"],
                         arms={**p["delta_pct"], "P1": p["predicted_delta"]}))
print("Slurm rows", len(rows), "batches", sorted({r["batch"] for r in rows}))
def cell(r): return f"GA{r['ga']}/{'rem' if r['nat'] > 1 else 'add'}"
cnt = collections.Counter(cell(r) for r in rows); print(dict(cnt))
for c in ("GA2/rem", "GA3/rem"):
    rs = [r for r in rows if cell(r) == c]
    if not rs: continue
    arms = sorted(set.intersection(*[set(r["arms"]) for r in rs]))
    print(f"== {c}: n {len(rs)}, resolved gains {sum(r['res'] and r['obs'] < 0 for r in rs)}")
    for a in arms:
        err = [abs(math.log((100 + r["arms"][a]) / (100 + r["obs"]))) for r in rs]
        calls = [r for r in rs if r["arms"][a] < 0]
        wins = sum(r["res"] and r["obs"] < 0 for r in calls)
        print(f"   {a:9s} median |log err| {st.median(err):.4f}  median pred {st.median(r['arms'][a] for r in rs):+7.1f}%  calls {len(calls):3d} wins {wins:3d}")
print("==== GA2 additions and by batch")
for c in ("GA2/add", "GA3/add"):
    rs = [r for r in rows if cell(r) == c]
    for a in ("F0", "Fp8", "Fp-reuse", "F2+GA3", "P1", "zero"):
        if not all(a in r["arms"] for r in rs): continue
        err = [abs(math.log((100 + r["arms"][a]) / (100 + r["obs"]))) for r in rs]
        print(f"   {c} {a:9s} n {len(rs)} median |log err| {st.median(err):.4f}  median pred {st.median(r['arms'][a] for r in rs):+7.1f}%")
for c in ("GA2/rem", "GA2/add"):
    for b in sorted({r["batch"] for r in rows}):
        rs = [r for r in rows if cell(r) == c and r["batch"] == b]
        if not rs: continue
        e = {a: st.median(abs(math.log((100 + r["arms"][a]) / (100 + r["obs"]))) for r in rs) for a in ("F0", "Fp8", "zero")}
        print(f"   {c} S{b:02d} n {len(rs):4d}  F0 {e['F0']:.4f}  Fp8 {e['Fp8']:.4f}  zero {e['zero']:.4f}")
print("==== GA2 additions F2+GA3 vs F0 per batch (paired median-error difference, point only)")
for b in sorted({r["batch"] for r in rows}):
    rs = [r for r in rows if cell(r) == "GA2/add" and r["batch"] == b]
    if not rs: continue
    e = {a: st.median(abs(math.log((100 + r["arms"][a]) / (100 + r["obs"]))) for r in rs) for a in ("F0", "F2+GA3", "Fp8", "zero")}
    gains = sum(r["res"] and r["obs"] < 0 for r in rs)
    print(f"   S{b:02d} n {len(rs):4d}  F0 {e['F0']:.4f}  F2+GA3 {e['F2+GA3']:.4f}  diff {e['F2+GA3']-e['F0']:+.4f}  resolved gains {gains}")
