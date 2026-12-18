#!/usr/bin/env bash
# Usage: tools/cpu11/replay.sh wgm --check|--write  (CPU only, from polymorphic-tensile)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
if [[ -e /dev/dxg && ! /dev/dxg -ef /dev/null ]]; then
    exec unshare -rm bash -ec 'mount --bind /dev/null /dev/dxg; test /dev/dxg -ef /dev/null; exec "$@"' _ "$here/replay.sh" "$@"
fi
export HIP_VISIBLE_DEVICES=-1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd "$here/../.."
case "${1:-}" in
    wgm)
        shift
        data="$HOME/pt-data/codex-gfx1201-10"
        export PYTHONPATH="tools:tools/demand:$data/native/py:$data/issue"
        exec python3 -B -m cpu11.native "$@" ;;
    *) echo 'Usage: tools/cpu11/replay.sh wgm --check|--write' >&2; exit 2 ;;
esac
