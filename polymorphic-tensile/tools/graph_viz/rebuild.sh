#!/usr/bin/env bash
# Usage: tools/graph_viz/rebuild.sh [-o OUT.html] [--no-browser]
#
# The one rebuild command for the graph and its viewer (graph/schema-v2.md "Rebuild").
# From any directory; it works in polymorphic-tensile/. In order:
#   1. python3 tools/graph_core.py build: graph/graph-v2.json from tools/graph_core.py and
#      graph/param-graph.json. Its overlay_of pins the param graph (sha256_16, node and edge
#      counts), which is the binding the viewer checks.
#   2. Pins. Check overlay_of against param-graph.json, refresh any line for
#      graph-v2.json or param-graph.json in tools/graph_viz/evidence.sha256 (today it has
#      none: both are live inputs, bound by overlay_of), print both digests, verify the
#      P3 frozen record (tools/graph_viz/p3_record.py --check), and verify the graph
#      additions ledger against git (tools/graph_viz/additions.py --check): the rebuilt
#      overlay minus graph/graph-additions.json is exactly the overlay the retrodiction
#      records were written against, and each listed id is what its commit added. The
#      historical pins in evidence.sha256 are never rewritten here: a mismatch there is a
#      finding.
#   3. Regenerate the viewer: tools/graph_viz/generate.py -o OUT (default
#      $HOME/pt-data/graph-viz/graph.html, outside the repository).
#   4. Run the viewer tests, then tools/graph_viz/check_browser.py OUT when Playwright and
#      a Chromium are installed (skip with --no-browser).
# Any failure stops the script with a non-zero exit. A rebuilt graph-v2.json is a change to
# a tracked file: review `git diff graph/graph-v2.json` before committing it.
set -euo pipefail

out="$HOME/pt-data/graph-viz/graph.html"
browser=1
while [ $# -gt 0 ]; do
  case "$1" in
    -o) out="$2"; shift 2 ;;
    --no-browser) browser=0; shift ;;
    -h|--help) sed -n '2,23p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "usage: $0 [-o OUT.html] [--no-browser]" >&2; exit 2 ;;
  esac
done
case "$out" in /*) ;; *) out="$PWD/$out" ;; esac

cd "$(dirname "$0")/../.."
echo "== 1/4 build graph/graph-v2.json"
python3 -B tools/graph_core.py build

echo "== 2/4 pins"
python3 -B - <<'EOF'
import hashlib
import json
from pathlib import Path

live = {name: hashlib.sha256(Path("graph", name).read_bytes()).hexdigest()
        for name in ("param-graph.json", "graph-v2.json")}
overlay = json.loads(Path("graph/graph-v2.json").read_text())["overlay_of"]
base = json.loads(Path("graph/param-graph.json").read_text())
if (overlay["sha256_16"] != live["param-graph.json"][:16]
        or overlay["nodes"] != len(base["nodes"]) or overlay["edges"] != len(base["edges"])):
    raise SystemExit("graph-v2.json overlay_of does not bind graph/param-graph.json")
manifest = Path("tools/graph_viz/evidence.sha256")
lines = manifest.read_text().splitlines()
refreshed = []
for i, line in enumerate(lines):
    digest, name = line.split("  ", 1)
    key = name.removeprefix("graph/")
    if key in live and digest != live[key]:
        lines[i] = f"{live[key]}  {name}"
        refreshed.append(name)
if refreshed:
    manifest.write_text("\n".join(lines) + "\n")
print(f"param-graph.json schema {base['schema']}, {len(base['edges'])} edges")
for name, digest in live.items():
    print(f"{digest}  graph/{name}")
print("overlay_of binds the param graph; evidence.sha256 lines refreshed:",
      ", ".join(refreshed) or "none (live inputs are not pinned there)")
EOF
python3 -B tools/graph_viz/p3_record.py --check
python3 -B tools/graph_viz/additions.py --check

echo "== 3/4 viewer"
mkdir -p "$(dirname "$out")"
python3 -B tools/graph_viz/generate.py -o "$out"

echo "== 4/4 tests"
(cd tools/graph_viz && python3 -B test_graph_viz.py)
if [ "$browser" = 1 ]; then
  if python3 -c "import playwright" 2>/dev/null \
      && { command -v chromium || command -v google-chrome; } >/dev/null; then
    (cd tools/graph_viz && python3 -B check_browser.py "$out")
  else
    echo "browser check skipped: Playwright or Chromium not installed"
  fi
fi
echo "rebuild complete: $out"
