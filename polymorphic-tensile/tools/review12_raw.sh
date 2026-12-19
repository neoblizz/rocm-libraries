#!/usr/bin/env bash
# Usage: tools/review12_raw.sh REV SG ST K2 LK FB  (or a pool sweep REV P01 P02 ...).
set -euo pipefail
cd "$(dirname "$0")/.."
pin=$(git rev-parse --verify "${1:?revision}^{commit}")
shift
(( $# )) || exit 2
python3 -B tools/review12_score.py "$pin" "$@"
tools/review12_snapshot.sh "$pin" env PYTHONPATH=tools:tools/demand python3 -B - "$@" <<'PY'
from datetime import datetime
from pathlib import Path
import sys

from eval12 import audit
from graph_origami.evidence import require, sha

for panel in sys.argv[1:]:
    source = 'codex-sweep12p' if panel.startswith('P') or panel == 'SG2' else 'codex-eval12'
    folder = Path.home() / 'pt-data' / source / (panel.lower() + '-timed1')
    public = audit.path(panel, 'labels.jsonl').read_bytes()
    proof = audit.collect(panel, folder)
    require(public == audit.labels(panel, proof), 'different public labels')
    lower, upper = map(datetime.fromisoformat, proof['windows']['first_batch_bracket'])
    pushed = datetime.fromisoformat(proof['start']['seal']['pushed'])
    require((lower - pushed).total_seconds() >= 60 and lower <= upper, 'D13')
    print(panel, sha(public)[:16], lower.isoformat(), 'margin_s', (lower - pushed).total_seconds(),
          'active_s', round(proof['windows']['suite_s'], 3), 'sampled zero %', round(proof['windows']['idle_pct'], 2))
PY
