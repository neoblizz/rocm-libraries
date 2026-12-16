#!/usr/bin/env bash
# Usage: polymorphic-tensile/bench/gfx1201/uso_col_gate_mutation_check.sh [RAW_GATE_CSV]   (CPU only)
#
# Checks that `uso_col_report.py gate` rejects incomplete or mismatched repeats (pt/codex-review
# rounds 14 and 17). Takes the raw option B gate CSV (default ~/pt-data/uso-column-mode/
# uso_col_optb_gate.csv), edits the last qwen2.5-7b-down b16 row repeat six ways (drop it;
# rep 3 -> 2, a duplicate; rep 3 -> 4; algo 729 -> 730; uso 1 -> 0; delete all three records of
# that clause), and requires that the original scores
# that (cell, arm, row) complete and uniform and every mutation scores it incomplete. Exit 0 iff so.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
raw="${1:-$HOME/pt-data/uso-column-mode/uso_col_optb_gate.csv}"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
python3 - "$raw" "$tmp" <<'PY'
import csv, os, sys
src, t = sys.argv[1:]
rows = list(csv.DictReader(open(src))); hdr = list(rows[0])
i, = [n for n, r in enumerate(rows) if r['shape'].startswith('qwen') and r['arm'] == 'b16'
      and r['clause'] == 'row' and r['rep'] == '3']
def w(name, rs):
    with open(os.path.join(t, name + '.csv'), 'w', newline='') as f:
        d = csv.DictWriter(f, hdr); d.writeheader(); d.writerows(rs)
w('orig', rows); w('drop', rows[:i] + rows[i + 1:])
key = lambda r: (r['shape'], r['tokens'], r['solution_index'], r['arm'], r['clause'])
w('delete3', [r for r in rows if key(r) != key(rows[i])])
for name, field, val in [('dup', 'rep', '2'), ('rep4', 'rep', '4'), ('algo730', 'algo', '730'), ('uso0', 'uso', '0')]:
    rs = [dict(r) for r in rows]; rs[i][field] = val; w(name, rs)
PY
fail=0
for c in orig drop dup rep4 algo730 uso0 delete3; do
  python3 "$here/uso_col_report.py" gate "$tmp/$c.csv" --out "$tmp/$c.sum.csv" > /dev/null
  got=$(python3 -c "
import csv,sys
r,=[r for r in csv.DictReader(open(sys.argv[1])) if r['shape'].startswith('qwen') and r['arm']=='b16' and r['clause']=='row']
print(r['complete'], r['uniform_all_reps'], r['run_to_run_identical'])" "$tmp/$c.sum.csv")
  want="0 0 0"; [ "$c" = orig ] && want="1 1 1"
  [ "$got" = "$want" ] && v=ok || { v=WRONG; fail=1; }
  echo "$c: complete/uniform/run-to-run = $got (want $want) $v"
done
exit $fail
