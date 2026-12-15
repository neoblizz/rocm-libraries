#!/usr/bin/env python3
# Usage: phase-done.sh STATUS.md  -> exit 0 if the session's Phase is DONE or BLOCKED, else 1.
# Accepts (case-insensitive, first Phase occurrence only): "Phase: DONE", "**Phase:** DONE", "- Phase - BLOCKED",
# and a "## Phase" heading whose next non-empty line starts with DONE/BLOCKED.
import re, sys
try:
    lines = open(sys.argv[1], encoding='utf-8', errors='replace').read().splitlines()
except OSError:
    sys.exit(1)
clean = lambda l: re.sub(r'^[\s\-]+', '', re.sub(r'[*_#>`]', '', l)).strip()
fin = lambda t: bool(re.match(r'(done|blocked)\b', t, re.I))
for i, l in enumerate(lines):
    t = clean(l)
    m = re.match(r'phase\b\s*[:=\-]?\s*(.*)$', t, re.I)
    if not m:
        continue
    rest = m.group(1).strip()
    if rest:
        sys.exit(0 if fin(rest) else 1)
    for l2 in lines[i + 1:]:
        t2 = re.sub(r'^phase\b\s*[:=\-]?\s*', '', clean(l2), flags=re.I)
        if t2:
            sys.exit(0 if fin(t2) else 1)
    sys.exit(1)
sys.exit(1)
