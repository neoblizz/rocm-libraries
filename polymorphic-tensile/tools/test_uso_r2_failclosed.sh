#!/usr/bin/env bash
# Usage: tools/test_uso_r2_failclosed.sh [COLMODE_DIR] [GATEPINS_DIR]
#
# Session uso-fp8-r2 correction round: negative tests. Each case corrupts a COPY of real raw logs
# (reviewer rounds 12/16) and requires tools/uso_r2_analyze.py / tools/uso_r2_gate_score.py to
# EXIT NON-ZERO; the unmodified copies must pass. CPU only. Raw logs are never modified.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COLDIR="${1:-$HOME/pt-data/uso-fp8-r2/colmode}"
GATEDIR="${2:-$HOME/pt-data/uso-fp8-r2/gatepins}"
PRED="$HERE/../data/uso_r2_predictions_gfx1201.csv"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
fail=0
ana() { python3 -I "$HERE/uso_r2_analyze.py" --timing-dir "$1" --pred "$PRED" --boot 20 >"$T/out" 2>&1; }
fresh() { rm -rf "$T/c"; mkdir "$T/c"; cp "$COLDIR"/cells.txt "$COLDIR"/time_*.txt "$T/c/"; }
expect() { # name, want(0|1), rc
  if { [ "$2" = 0 ] && [ "$3" = 0 ]; } || { [ "$2" = 1 ] && [ "$3" != 0 ]; }; then echo "PASS $1"
  else echo "FAIL $1 (rc=$3)"; tail -3 "$T/out"; fail=1; fi; }
f1=time_f8_f8_f32_llama3-8b-kv_t512.txt
fresh; ana "$T/c"; expect "unmodified COL dir accepted" 0 $?
fresh; sed -i '/^VALID uso=2 /d' "$T/c/$f1"; ana "$T/c"; expect "COL log missing VALID uso=2" 1 $?
fresh; sed -i '0,/^BLK 3 2 COL/s//BLK 3 2 POL/' "$T/c/$f1"; ana "$T/c"; expect "one COL slot relabelled POL" 1 $?
fresh; cp "$T/c/$f1" "$T/c/time_f8_f8_f32_llama3-8b-kv_t512_copy.txt"; ana "$T/c"; expect "duplicate key (second copy)" 1 $?
fresh; rm "$T/c/$f1"; ana "$T/c"; expect "planned cell missing" 1 $?
fresh; sed -i '1s/colmode=2/colmode=3/' "$T/c/$f1"; ana "$T/c"; expect "unknown colmode" 1 $?
fresh; sed -i '1s/ colmode=2//' "$T/c/$f1"; ana "$T/c"; expect "mixed COL/POL dir" 1 $?
fresh; sed -i '0,/^BLK 2 4 NUL .*/{//d}' "$T/c/$f1"; ana "$T/c"; r=$?
grep -q "dropped $f1" "$T/out" && [ $r = 0 ] && echo "PASS partial round dropped, listed" || { echo "FAIL partial round"; fail=1; }
# gate scorer (row/uso0 if present, else col legacy)
if ls "$GATEDIR"/gate_row_uso0_*.txt >/dev/null 2>&1; then M=row; X=""; else M=col; X=--allow-legacy; fi
gs() { python3 -I "$HERE/uso_r2_gate_score.py" --mode $M --uso 0 $X --dir "$1" >"$T/out" 2>&1; }
gfresh() { rm -rf "$T/g"; mkdir "$T/g"; cp "$GATEDIR"/gate_${M}_uso0_*.txt "$T/g/"; }
g1=$(ls "$GATEDIR"/gate_${M}_uso0_*.txt | head -1 | xargs basename)
gfresh; gs "$T/g"; expect "gate $M: unmodified accepted" 0 $?
gfresh; sed -i '0,/^ALGO /{//d}' "$T/g/$g1"; gs "$T/g"; expect "gate $M: one repeat missing" 1 $?
gfresh; sed -i '0,/^NONFINITE \([0-9]*\) 0/s//NONFINITE \1 3/' "$T/g/$g1"; gs "$T/g"; expect "gate $M: non-finite output" 1 $?
gfresh; rm "$T/g/$g1"; gs "$T/g"; expect "gate $M: missing pin" 1 $?
gfresh; sed -i '1s/pin=[0-9]*/pin=1/' "$T/g/$g1"; gs "$T/g"; expect "gate $M: header pin mismatch" 1 $?
[ -z "$X" ] && { gfresh; sed -i 's/ alpha=[0-9.e-]*$//' "$T/g/$g1"; gs "$T/g"; expect "gate $M: SUMMARY without alpha" 1 $?; }
# rule checker (Task 3): the policy evidence must fail closed too
RAWDIR="${RAWDIR:-$HOME/pt-data/uso-fp8-r2/raw}"
rc_() { python3 -I "$HERE/uso_r2_rule_check.py" --raw-dir "$1" >"$T/out" 2>&1; }
rfresh() { rm -rf "$T/r"; mkdir "$T/r"; cp "$RAWDIR"/rule_*.txt "$T/r/"; }
r1=$(ls "$RAWDIR"/rule_*f32*.txt | grep -m1 'uso0' | xargs basename)
rfresh; rc_ "$T/r"; expect "rule: unmodified accepted" 0 $?
rfresh; sed -i '/^ALGO /d;s/ran=[0-9]*/ran=0/;s/uniform=[0-9]*/uniform=0/;s/nonuniform=[0-9]*/nonuniform=0/' "$T/r/$r1"; rc_ "$T/r"; expect "rule: no admitted IDs" 1 $?
rfresh; sed -i '0,/_MT[0-9]*x[0-9]*x[0-9]*_/s//_MTX_/' "$T/r/$r1"; rc_ "$T/r"; expect "rule: missing MT" 1 $?
rfresh; grep -m1 '^ALGO ' "$T/r/$r1" >> "$T/r/$r1"; rc_ "$T/r"; expect "rule: repeated ALGO (partial repeats)" 1 $?
rfresh; sed -i '/^SUMMARY/d' "$T/r/$r1"; rc_ "$T/r"; expect "rule: incomplete run (no SUMMARY)" 1 $?
rfresh; sed -i 's/ name=/ col0=1 name=/' "$T/r/$r1"; rc_ "$T/r"; expect "rule: col0 field before name (new harness format)" 0 $?
exit $fail
