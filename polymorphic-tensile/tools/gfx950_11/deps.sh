#!/usr/bin/env bash
# Usage: bash tools/gfx950_11/deps.sh (stage pinned archives only; install on compute)
set -euo pipefail
umask 077
bundle=$HOME/pt-data/codex-gfx950-11/bundle
mkdir -p "$bundle/wheels"
cd "$bundle"
space() {
    df -B1G --output=avail /
    (( $(df -B1 --output=avail / | tail -1) >= 50 * 1024**3 ))
    (( $(du -sb .. | cut -f1) < 900000000 ))
}
if [[ ! -f msgpack.tar.gz ]]; then
    space
    curl -q -fsSL --retry 2 -o msgpack.tar.gz.tmp \
        https://github.com/msgpack/msgpack-c/releases/download/cpp-6.1.0/msgpack-cxx-6.1.0.tar.gz
    mv msgpack.tar.gz.tmp msgpack.tar.gz
fi
echo '23ede7e93c8efee343ad8c6514c28f3708207e5106af3b3e4969b3a9ed7039e7  msgpack.tar.gz' | sha256sum -c -
space
python3 -m pip --isolated --disable-pip-version-check download --quiet --no-cache-dir --no-deps \
    -d wheels --only-binary=:all: --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 \
    --python-version 3.12 --implementation cp --abi cp312 \
    PyYAML==6.0.2 joblib==1.5.3 msgpack==1.1.2 filelock==3.25.2 packaging==26.0 \
    numpy==2.2.6 pandas==2.3.3 python-dateutil==2.9.0.post0 pytz==2025.2 tzdata==2025.2 six==1.17.0 \
    nanobind==2.6.1 ninja==1.11.1.4 pip==24.3.1 setuptools==80.9.0 wheel==0.45.1
space
sha256sum msgpack.tar.gz wheels/*.whl >DEPS
