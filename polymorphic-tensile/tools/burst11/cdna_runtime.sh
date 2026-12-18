#!/bin/bash
# Usage: inside ptslurm --nogpu: bash ../../stage/cdna_runtime.sh
set -euo pipefail
[[ $SLURM_JOB_NAME == pt-* && $HIP_VISIBLE_DEVICES == -1 && $PT_CPU_ONLY == 1 && -z $ROCR_VISIBLE_DEVICES ]]
[[ $PWD == "$PT_JOB_DIR" && $(cat "$ROCM_PATH/.info/version") == 7.1.0 ]]
base=$(realpath ../..)
install=$base/cdna-runtime
work=$base/cdna-build
mkdir "$work" "$install"
cd "$base/libdrm-build"
sha256sum -c - <<'EOF'
3bb35db8700c2a0b569f2c6729a53f5495786856b310854c8de57782a22bddac  libdrm-2.4.128.tar.xz
77706e2368a00d789c097632ccf4fc39251fba56d03e1e1b262559a3c7a08f5b  meson-1.5.2-py3-none-any.whl
EOF
tar xJf libdrm-2.4.128.tar.xz -C "$work"
python3 -m pip install --no-index --no-deps --no-cache-dir --target "$work/py" meson-1.5.2-py3-none-any.whl
export PYTHONPATH=$work/py
cd "$work"
python3 -m mesonbuild.mesonmain setup build libdrm-2.4.128 --prefix="$install" --libdir=lib \
    --buildtype=release -Dauto_features=disabled -Damdgpu=enabled -Dtests=false
ninja -C build -j6 install
cd "$install"
echo '392124cc7a41fefc6493c598b8b18b2b0e48874f7311a3341e560e02d696ceb0  share/libdrm/amdgpu.ids' | sha256sum -c -
for item in "$ROCM_PATH"/* "$ROCM_PATH"/.info; do
    name=${item##*/}
    if [[ ! -e $name ]]; then
        ln -s "$item" "$name"
    elif [[ -d $name ]]; then
        for child in "$item"/*; do
            if [[ ! -e $name/${child##*/} ]]; then ln -s "$child" "$name/"; fi
        done
    fi
done
test lib/libamdhip64.so -ef "$ROCM_PATH/lib/libamdhip64.so"
export LD_LIBRARY_PATH=$install/lib:$install/llvm/lib
ldd -r lib/libamdhip64.so > "$PT_JOB_DIR/hip.links" 2>&1
! grep -Eq 'undefined symbol|not found' "$PT_JOB_DIR/hip.links" || exit 1
for library in libdrm.so.2 libdrm_amdgpu.so.1; do
    grep -F "$library => $install/lib/$library " "$PT_JOB_DIR/hip.links"
done
sha256sum lib/libdrm.so.2 lib/libdrm_amdgpu.so.1 share/libdrm/amdgpu.ids lib/libamdhip64.so \
    lib/libhsa-runtime64.so.1 bin/rocminfo > "$PT_JOB_DIR/cdna.sha256"
