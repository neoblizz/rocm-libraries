#!/usr/bin/env bash
# Usage: tools/gfx1201_10/wgm_build.sh [empty-output-directory]. CPU-only overlay on the checked probe.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
data=${1:-$HOME/pt-data/codex-gfx1201-10/wgm}
if [[ -e /dev/dxg && ! /dev/dxg -ef /dev/null ]]; then
    exec unshare -rm bash -ec 'mount --bind /dev/null /dev/dxg; exec "$@"' _ "$here/wgm_build.sh" "$@"
fi
[[ ! -e $data/wgm_gate && ! -e $data/wgm_primary ]]
"$here/../gfx1201_9/build.sh" "$data" <(cat "$here/checked.patch" "$here/wgm.patch")
