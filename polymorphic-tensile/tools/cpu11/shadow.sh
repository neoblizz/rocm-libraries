#!/usr/bin/env bash
# Usage: tools/cpu11/shadow.sh support|controls|heldout [EVAL_REGISTRATION] --write|--check (CPU only).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
if [[ -e /dev/dxg && ! /dev/dxg -ef /dev/null ]]; then
    exec unshare -rm bash -ec 'mount --bind /dev/null /dev/dxg; test /dev/dxg -ef /dev/null; exec "$@"' _ "$here/shadow.sh" "$@"
fi
cd "$here/../.."
data="$HOME/pt-data/codex-gfx1201-10"
export HIP_VISIBLE_DEVICES=-1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH="tools:tools/demand:$data/native/py:$data/issue"
case "${1:-}" in
    support) shift; exec python3 -B -m cpu11.support "$@" ;;
    controls) shift; exec python3 -B -m cpu11.forecast "$@" ;;
    heldout) shift; exec python3 -B -m cpu11.heldout "$@" ;;
    *) echo 'usage: tools/cpu11/shadow.sh support|controls|heldout [EVAL_REGISTRATION] --write|--check' >&2; exit 2 ;;
esac
