# Origami: expose the gfx1260 compiler limits without pricing a device

**Review scope:** a new host-only, opt-in lookup, not GPU support. The
product-only local branch `pt/handoff-origami-gfx1260` is based on
`268675db651c93441d66d8cce1babe4f32e12e74`. Only the session branch is
published. The same three diffs travel in `handoff/origami-gfx1260/`:

| Commit | Patch | Effect under `shared/origami/` |
|---|---|---|
| `f24e55f9856` | `0001-target.patch` | `include/origami/hardware.hpp:hardware_t::get_unpriced_architecture` and checked LDS rounding |
| `9201ef23ec2` | `0002-tests.patch` | `tests/test_origami.cpp:[gfx1260]` limits, exact names and model-factory rejection |
| `1b34d993faa` | `0003-docs.patch` | `README.md:Compiler targets without a latency model` source and non-guarantees |

Apply in order with `git apply` at repo root, or use the clean extraction
command below. The required Origami tree is `d15d2447b884552ffce175b1a29c9b1d1bb7d907`.
The hashes of the patches and six public documents are in
`graph/cpu11/gfx1260-mock.json:patches,source_sha256`. Each field cites a
specific definition in [the source table](../notes/codex-cpu11.md#b1-a-compiler-target-not-a-device-model).

**Why separate?** On this base, `src/origami/hardware.cpp:get_hardware_for_properties`,
`get_hardware_for_arch` and `is_hardware_supported` couple the existing
enum to performance support. Keeping the new descriptor outside that enum
preserves those refusals, even with a supplied XCD count. No new device
dispatch, model selection, instruction timings or default XCD guesses.
The addressable LDS and VGPR limits are necessary checks, not occupancy.
No transfer of gfx1250 scheduling, ABI or rates.

**Cost.** The only production code is 27 added header lines. An opt-in
caller gets a value descriptor and integer rounding. No new instance
members of `hardware_t`, data packing, device instructions, allocations,
workspace or launches. `CMakeLists.txt:_origami_stamp_files` includes
the modified header, so the OLC source stamp changes. No claim of a
bit-identical host binary or measured performance. This is not a kernel
change; no bitwise target output, timing, power or counter evidence exists.

**CPU reproduction.** From `polymorphic-tensile/` with ROCm host headers,
amdclang++, CMake, Ninja and Catch2 3 (set `CATCH_PREFIX` to its install):

```sh
tools/cpu11/replay.sh gfx1260 --check
python3 -B -m unittest discover -s tools/cpu11
```

The wrapper masks `/dev/dxg` before configuration, compilation or running
tests. `GPU_TARGETS=gfx1201` suppresses discovery; there is no target
codegen. The build at `c1797e7f932` passed 255/255 native tests, including
31 assertions in the two new cases. `tools/cpu11/mock.cpp:main` checks a
synthetic property refusal and invokes `src/origami/gemm.cpp:wgm_to_grid`
on one fixed grid. `graph/cpu11/gfx1260-mock.json:fixture` records the 55
coordinates by digest, six negative mutations, and the graph's 5 → 1 start
change. This is geometry only. For the missing inputs and null delta see
`graph/edits/codex-cpu11-gfx1260.json:hardware_inputs,reason`.
