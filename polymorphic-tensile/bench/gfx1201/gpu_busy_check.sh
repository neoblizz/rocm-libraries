# Sourced helper: gpu_busy_check -- best-effort "is the GPU already in heavy use" check for WSL,
# where `rocm-smi --showuse` does not work (ERROR:root:Driver not initialized (amdgpu not found in
# modules); confirmed, see polymorphic-tensile/notes/baseline-gfx1201.md). `fuser /dev/dxg` does
# list every process with the WSL GPU device node open, but that includes build-toolchain
# processes that merely link the HIP runtime without ever launching a kernel (observed: a
# TensileLite `create-library` asm-generation run and its joblib workers all show up). So this
# checks for actual GPU *workload* binaries specifically, not every /dev/dxg opener.
gpu_busy_check() {
  local busy
  busy=$(pgrep -f 'hipblaslt-bench|hipblaslt-test|determinism_harness|invariance_harness|hipblaslt-sequence' | grep -v "^$$\$" || true)
  if [ -n "$busy" ]; then
    echo "GPU busy check: found a running hipblaslt bench/test/harness process(es):" >&2
    ps -o pid,cmd -p $(echo "$busy" | tr '\n' ',' | sed 's/,$//') >&2
    return 1
  fi
  return 0
}
