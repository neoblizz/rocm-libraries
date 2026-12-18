#!/usr/bin/env bash
# Usage: PT_EVAL_CLEAR=REVIEWED_EVAL11_SHA bash tools/sk11/pool.sh inventory | stage | generator | library NT | build | packets
set -euo pipefail
cd "$(dirname "$0")/../.."
df -B1G --output=avail / >&2
(( $(df -B1 --output=avail / | tail -1) >= 50 * 1024**3 ))
: "${PT_POOL_HOST:?use only the primary pool}" "${PT_EVAL_CLEAR:?review the evaluator schedule and pin its tip}"
git fetch -q origin pt/codex-eval11 pt/codex-sk11
test "$(git rev-parse "$PT_EVAL_CLEAR")" = "$(git rev-parse origin/pt/codex-eval11)" || { echo 'Review new evaluator status' >&2; exit 75; }
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/pt/codex-sk11)"
git diff --quiet HEAD -- tools/sk11 orchestration/bin/ptpool orchestration/ptpool.sh
remote=pt-data/codex-sk11
pool() { ssh -o BatchMode=yes -- "$PT_POOL_HOST" "$@"; }
check='test ! -e ~/pt-locks/pool/HOLD'
pool "$check" || { echo 'Yield: HOLD or unreachable' >&2; exit 75; }
case "$1" in
    inventory)
        pool "$check && bash ~/pt-pool/ptpool.sh nogpu nice -n 19 timeout 30 bash -se" <<'REMOTE'
set -euo pipefail
test "$HIP_VISIBLE_DEVICES" = -1
df -B1G --output=avail "$HOME" / /tmp; free -g
cd "$HOME/pt-data/codex-detaxis/host"
sha256sum build-gfx942/{library/libhipblaslt.so,tensilelite/libtensilelite-host.so}
for path in src/projects/hipblaslt/tensilelite/scripts/generator-bootstrap build-gfx942/{tensilelite-generator/python,tensilelite/rocisa,origami} src/shared/origami; do
    if test -d "$path"; then du -sh "$path"; else echo "absent $path"; fi
done
find build-gfx942 -name '_rocisa*.so' -o -name 'liborigami*' -o -name 'libstinkytofu*' | head -15
cmake --version | head -1; python3 --version; /opt/rocm/bin/amdclang++ --version | head -1
python3 -c 'import importlib.util as util; print({m:bool(util.find_spec(m)) for m in "yaml msgpack joblib nanobind tqdm numpy packaging psutil rich networkx".split()})'
test ! -e "$HOME/pt-locks/pool/HOLD"
REMOTE
        ;;
    *) echo 'unsupported action' >&2; exit 2 ;;
esac
