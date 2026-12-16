#!/usr/bin/env bash
# Usage: polymorphic-tensile/bench/gfx1201/uso_col_gate_mutation_check.sh [RAW_GATE_CSV]   (CPU only)
#
# Checks that `uso_col_report.py gate` rejects incomplete or mismatched evidence (pt/codex-review
# rounds 14, 17 and 28; pt/codex-review-2 round 3). Takes the raw option B gate CSV (default
# ~/pt-data/uso-column-mode/uso_col_optb_gate.csv: 2 cells x base,uso1,b4,b8,b16 x row/col x 3
# repeats) and declares that frame.
#
# Triple mutations edit the last qwen2.5-7b-down b16 row repeat six ways (drop it; rep 3 -> 2, a
# duplicate; rep 3 -> 4; algo 729 -> 730; uso 1 -> 0; delete all three records of that clause).
# Seven more damage that repeat's record (pt/codex-review-2 round 15): K 18944 -> 18943 (shape
# differs within the cell), of 3584 -> 128 (not the row clause's extent N_out), first_diff -1 -> 1
# with 1 distinct, hash -> "failed", col0 emptied, kernel -> "stale", and a NO_RUN record added for
# the same triple. The original must exit 0 and score that (cell, arm, row) complete and uniform;
# every mutation must exit 1 and score it 0/0/0 (incomplete or invalid).
#
# Frame mutations must exit 2 and write no summary: every Qwen record deleted (count and named
# declarations), the Qwen cell moved to another token count (named declaration), an undeclared
# arm added, and no declaration at all. A count declaration cannot see a moved cell; the named
# one can, which is why both are tested. Exit 0 iff every case behaves so.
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
for name, field, val in [('dup', 'rep', '2'), ('rep4', 'rep', '4'), ('algo730', 'algo', '730'), ('uso0', 'uso', '0'),
                         ('k18943', 'K', '18943'), ('of128', 'of', '128'), ('fd1', 'first_diff', '1'),
                         ('hashfailed', 'hash', 'failed'), ('col0empty', 'col0', ''), ('kstale', 'kernel', 'stale')]:
    rs = [dict(r) for r in rows]; rs[i][field] = val; w(name, rs)
norun = dict(rows[i], rep='0', kernel='NO_RUN refused=1',
             **{f: '' for f in ('algo', 'distinct', 'of', 'first_diff', 'hash', 'col0')})
w('alsorefused', rows + [norun])
w('lostcell', [r for r in rows if not r['shape'].startswith('qwen')])
w('movedcell', [dict(r, tokens='256') if r['shape'].startswith('qwen') else r for r in rows])
w('extraarm', rows + [dict(r, arm='b32') for r in rows if key(r) == key(rows[i])])
PY
cells=2; arms=base,uso1,b4,b8,b16
named=llama3-8b-down:128:729,qwen2.5-7b-down:128:729
fail=0
verdict() {  # name want_rc got_rc want got [what]
  [ "$2" = "$3" ] && [ "$4" = "$5" ] && v=ok || { v=WRONG; fail=1; }
  echo "$1: exit $3 (want $2), ${6:-complete/uniform/run-to-run} = $5 (want $4) $v"
}
for c in orig drop dup rep4 algo730 uso0 delete3 k18943 of128 fd1 hashfailed col0empty kstale alsorefused; do
  rc=0; python3 "$here/uso_col_report.py" gate "$tmp/$c.csv" --expect-cells $cells --expect-arms $arms \
    --out "$tmp/$c.sum.csv" > /dev/null || rc=$?
  got=$(python3 -c "
import csv,sys
r,=[r for r in csv.DictReader(open(sys.argv[1])) if r['shape'].startswith('qwen') and r['arm']=='b16' and r['clause']=='row']
print(r['complete'], r['uniform_all_reps'], r['run_to_run_identical'])" "$tmp/$c.sum.csv")
  if [ "$c" = orig ]; then verdict "$c" 0 $rc "1 1 1" "$got"; else verdict "$c" 1 $rc "0 0 0" "$got"; fi
done
# Named declaration on the original: accepted, same summary as the count declaration.
rc=0; python3 "$here/uso_col_report.py" gate "$tmp/orig.csv" --expect-cells $named --expect-arms $arms \
  --out "$tmp/named.sum.csv" > /dev/null || rc=$?
cmp -s "$tmp/named.sum.csv" "$tmp/orig.sum.csv" && same="same summary" || same="different summary"
verdict "orig (named cells)" 0 $rc "same summary" "$same" "vs count declaration"
for c in "lostcell $cells" "lostcell $named" "movedcell $named" "extraarm $cells" "orig"; do
  set -- $c
  rc=0
  if [ $# = 2 ]; then
    python3 "$here/uso_col_report.py" gate "$tmp/$1.csv" --expect-cells "$2" --expect-arms $arms \
      --out "$tmp/$1.frame.csv" > "$tmp/$1.out" 2>&1 || rc=$?
    label="$1 (--expect-cells ${2%%:*}...)"; [ "$2" = $cells ] && label="$1 (--expect-cells $2)"
  else
    python3 "$here/uso_col_report.py" gate "$tmp/$1.csv" --out "$tmp/$1.frame.csv" > "$tmp/$1.out" 2>&1 || rc=$?
    label="$1 (no declaration)"
  fi
  [ -e "$tmp/$1.frame.csv" ] && written="summary written" || written="nothing written"
  grep -q Traceback "$tmp/$1.out" && written="$written, traceback"
  verdict "$label" 2 $rc "nothing written" "$written" "output"
  rm -f "$tmp/$1.frame.csv"
done
exit $fail
