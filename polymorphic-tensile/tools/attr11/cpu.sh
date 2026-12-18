#!/usr/bin/env bash
# Usage: tools/attr11/cpu.sh python3 -B -m attr11.plan [--write]
set -euo pipefail
export HIP_VISIBLE_DEVICES=-1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH=tools
case " $* " in
    *' -m attr11.plan27 '*|*' -m attr11.read27 '*|*' -m attr11.run27 '*|*' -m attr11.read34 '*|*' -m attr11.run34 '*|*' -m attr11.read36 '*)
        export PYTHONPATH="$HOME/pt-data/codex-attr11/t27/v1/peer:tools:tools/demand:$HOME/pt-data/codex-ga3-10/handoff/pybuild/py" ;;
    *' -m attr11.plan19 '*|*' -m attr11.read19 '*|*' -m attr11.run19 '*)
        export PYTHONPATH="$HOME/pt-data/codex-attr11/t19/v1/peer:tools" ;;
    *' -m attr11.plan '*|*' -m attr11.native '*|*' -m attr11.read '*)
        export PYTHONPATH="$HOME/pt-data/codex-attr11/v1/peer:tools" ;;
esac
exec bash tools/attr11/headroom.sh unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec "$@"' sh "$@"
