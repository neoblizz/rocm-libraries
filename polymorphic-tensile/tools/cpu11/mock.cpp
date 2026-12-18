// Usage: tools/cpu11/replay.sh gfx1260 --check
#include <origami/gemm.hpp>
#include <origami/hardware.hpp>

#include <cstring>
#include <iostream>
#include <stdexcept>

int main() {
  using hardware = origami::hardware_t;
  constexpr char name[] = "gfx1260";
  const auto target = hardware::get_unpriced_architecture(name);
  if (!target) return 1;

  size_t wave, threads, lds, vgprs;
  origami::workgroup_mapping_t mapping{};
  if (!(std::cin >> wave >> threads >> lds >> vgprs >> mapping.wgm >> mapping.wgmxcc)) return 1;
  const auto allocated = target->rounded_lds_bytes(lds);
  if (!wave || !threads || threads % wave || wave != target->default_wavefront_size ||
      !allocated || !vgprs || vgprs > target->addressable_arch_vgprs_wave32 ||
      mapping.wgm != 8 || mapping.wgmxcc != 1) return 2;

  hipDeviceProp_t props{};
  std::memcpy(props.gcnArchName, name, sizeof(name));
  if (hardware::is_hardware_supported(props)) return 3;
  try {
    hardware::get_hardware_for_properties(props);
    return 3;
  } catch (const std::runtime_error& error) {
    if (!std::strstr(error.what(), "unsupported architecture: gfx1260")) return 3;
  }

  const auto [major, minor, stepping] = target->isa;
  std::cout << major << ' ' << minor << ' ' << stepping << ' ' << target->elf_machine << ' '
            << target->default_wavefront_size << ' ' << target->max_addressable_lds_bytes << ' '
            << target->lds_allocation_granule_bytes << ' ' << target->lds_encoding_granule_bytes
            << ' ' << target->lds_banks << ' ' << target->vmem_cache_line_bytes << ' '
            << target->addressable_arch_vgprs_wave32 << ' ' << target->supports_workgroup_clusters
            << '\n' << threads / wave << ' ' << *allocated << '\n';
  const origami::dim4_t grid{1, 5, 11, 1};
  for (size_t index = 0; index < grid.total(); ++index) {
    const auto tile = origami::gemm::wgm_to_grid(grid, mapping, index);
    if (tile.b || tile.k) return 4;
    std::cout << tile.m << ' ' << tile.n << '\n';
  }
}
