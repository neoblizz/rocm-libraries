#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/cov12b/peer.sh [--write]  (after registration, no GPU)
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ $# == 0 || ($# == 1 && $1 == --write) ]]
: "${PT_POOL_HOST:?set primary alias privately}"
cpu=(tools/cover11/cpu.sh python3 -B)
folder=$HOME/pt-data/codex-cov12b
git fetch -q origin
"${cpu[@]}" -m cov12b.control recheck >"$folder/b1ab-recheck.json"
"${cpu[@]}" - <<'PY' >"$folder/ab.in"
import sys
from cov12b import checks, control, fnuz
from graph_origami.evidence import parse, verified
sys.stdout.buffer.write(fnuz.pack_input(parse(verified(control.PLAN, checks.tips()[checks.OWNER]))))
PY
ssh -o BatchMode=yes -- "$PT_POOL_HOST" 'test ! -e ~/pt-locks/pool/HOLD &&
    test "$(df -Pk "$HOME" | awk "END{print \$4}")" -ge 4194304 &&
    cd ~/pt-data/codex-cov12b/abi4m && ~/pt-pool/ptpool.sh nogpu bash build.sh pack' \
    <"$folder/ab.in" >"$folder/ab.tsv"
"${cpu[@]}" - "$@" <<'PY'
import sys
from cov12b import control, directory
from graph_origami.evidence import parse, require, sha
from perfwave9.panel import save
bundle = control.jobs(remote=False)
build = parse(bundle[control.JOBS])['build']
require(build['input_sha256'] == sha((directory.DATA / 'ab.in').read_bytes()) and
        bundle[control.PACKETS] == (directory.DATA / 'ab.tsv').read_bytes(), 'different pool serialization')
for path, raw in bundle.items():
    save(path, raw, sys.argv[1:] == ['--write'])
    print(path.name, sha(raw))
print(parse(bundle[control.EDIT])['predicted_delta'])
PY
