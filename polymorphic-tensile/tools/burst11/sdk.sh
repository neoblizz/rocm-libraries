#!/bin/bash
# Usage: bash sdk.sh runtime|compiler|markers (inside ptslurm submit --nogpu; staged in bundle/).
set -euo pipefail
[[ $SLURM_JOB_NAME == pt-* && $HIP_VISIBLE_DEVICES == -1 && $PT_CPU_ONLY == 1 ]]
cd "$HOME/pt-data/codex-burst11/bundle"
prefix=$PWD/../sdk
root=$prefix/opt/rocm-7.1.0
echo '3a9d09d7bf7c1c0e19de43818b591b0b3ce236e33e7c0abb4bed7342cdf71132  rocm71.lock' | sha256sum -c -
install_vendor() {
    local digest=$1 file=$2 archive=debs/${2##*/}
    if [[ ! -e $archive ]]; then
        mkdir -p debs
        python3 -c 'import sys, urllib.request; urllib.request.urlretrieve("https://repo.radeon.com/rocm/apt/7.1/" + sys.argv[1], sys.argv[2])' "$file" "$archive.part"
        echo "$digest  $archive.part" | sha256sum -c -
        mv "$archive.part" "$archive"
    fi
    echo "$digest  $archive" | sha256sum -c -
    dpkg-deb -x "$archive" "$prefix"
}
case $1 in
    runtime) mkdir "$prefix"; select=(grep -v /rocm-llvm/) ;;
    compiler) test -s "$root/.info/version"; select=(grep /rocm-llvm/) ;;
    markers)
        test -s "$root/.info/version"
        install_vendor c92c81db9e4f96f970ee7cebd25d3f7d2e269048137406de291ec54df3df8d5b \
            pool/main/r/roctracer-dev/roctracer-dev_4.1.70100.70100-20~24.04_amd64.deb
        test -e "$root/lib/libroctx64.so" && test -e "$root/include/roctracer/roctx.h" || exit 3
        exit 0 ;;
    *) exit 2 ;;
esac
"${select[@]}" rocm71.lock | while read -r digest file; do
    install_vendor "$digest" "$file"
done
test "$(cat "$root/.info/version")" = 7.1.0
if [[ $1 == runtime ]]; then
    echo 'c0232ecf6f1eb754f09aa417376dc15a94cbc97a6ef4682eb0cd9337c7a4d96e  tools.sha256' | sha256sum -c -
    sha256sum -c tools.sha256
    python3 -m pip install --no-index --no-deps --no-cache-dir --target "$prefix/py" wheels/*.whl
    mkdir "$prefix/msgpack"
    tar -xzf msgpack-cxx.tar.gz --strip-components=1 -C "$prefix/msgpack"
    for header in zlib.h openssl/sha.h elf.h libelf.h python3.12/Python.h; do
        [[ -e /usr/include/$header ]] || echo "missing header $header"
    done
else
    ROCM_PATH="$root" PATH="$root/bin:$PATH" "$root/bin/hipcc" --version
fi
echo "verified $1"
