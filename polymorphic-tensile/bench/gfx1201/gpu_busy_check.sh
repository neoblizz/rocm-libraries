# Sourced helper: gpu_busy_check -- best-effort "is the GPU already in heavy use" check for WSL,
# where `rocm-smi --showuse` does not work (ERROR:root:Driver not initialized (amdgpu not found in
# modules); confirmed, see polymorphic-tensile/notes/baseline-gfx1201.md). `fuser /dev/dxg` does
# list every process with the WSL GPU device node open, but that includes build-toolchain
# processes that merely link the HIP runtime without ever launching a kernel (observed: a
# TensileLite `create-library` asm-generation run and its joblib workers all show up). So this
# checks for actual GPU *workload* binaries specifically, not every /dev/dxg opener.
#
# Deliberately NOT extended with this session's own `invariance_harness`: `pgrep -f` matches whole
# command lines, so any wrapper shell that merely MENTIONS the binary path (for example
# `HARNESS=~/pt-data/batch-invariance/invariance_harness_v2 ... policy_ab.sh`) matches itself and
# the check refuses to start. Tried it; it aborted a running sweep. Mutual exclusion between this
# session's own jobs is the flock in orchestration/gpu-lock.sh; this check exists only to notice
# work another tenant started OUTSIDE the lock, and the tools those sessions use are listed above.
gpu_busy_check() {
  local busy
  busy=$(pgrep -f 'hipblaslt-bench|hipblaslt-test|determinism_harness|hipblaslt-sequence' | grep -v "^$$\$" || true)
  if [ -n "$busy" ]; then
    echo "GPU busy check: found a running hipblaslt bench/test/harness process(es):" >&2
    ps -o pid,cmd -p $(echo "$busy" | tr '\n' ',' | sed 's/,$//') >&2
    return 1
  fi
  return 0
}
