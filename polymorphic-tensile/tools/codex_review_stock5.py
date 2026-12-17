#!/usr/bin/env python3
"""Usage: codex_review_stock5.py STOCK_BUILD [--rocm PATH] — CPU semantic traps, not timing. See review R83."""

import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from codex_review_graphrows import ROOT, Snapshot
from codex_review_menu5 import document
from codex_review_pub4 import git
from codex_review_queue import require


PROBE = r'''
#include <origami/gemm.hpp>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <limits>

int main() {
  using namespace origami;
  const auto hardware = hardware_t::get_hardware_for_arch(
      hardware_t::architecture_t::gfx942, 304, 65536, 262144, 16777216, 2000000);
  problem_t problem{};
  problem.size = {2048, 1152, 4480};
  problem.a_transpose = transpose_t::T;
  problem.b_transpose = transpose_t::N;
  problem.a_dtype = problem.b_dtype = problem.c_dtype = problem.d_dtype = problem.mi_dtype = data_type_t::Half;
  config_t config{};
  config.mt = {128, 128, 32};
  config.mi = {16, 16, 16};
  config.stream_k = 0;
  config.occupancy = 2;
  config.workgroup_mapping = 8;
  config.tensile().global_split_u = 1;
  const double refused = std::numeric_limits<double>::max();
  const double base = gemm::compute_total_latency(problem, hardware, config);
  const gemm::context_t before(problem, hardware, config);
  if (!std::isfinite(base) || base <= 0 || base == refused || before.num_wgs != 144) return 2;
  auto compare = [&](const char* name, const problem_t& input, const config_t& candidate) {
    const gemm::context_t after(input, hardware, candidate);
    const double cycles = gemm::compute_total_latency(input, hardware, candidate);
    std::cout << std::setprecision(17) << name << " WGM(in/out)=" << candidate.workgroup_mapping
              << "/" << after.wgm.wgm << " WG=" << after.num_wgs << " split=" << after.splitting_factor
              << " cycles=" << cycles << " delta=" << cycles - base << "\n";
    return after.num_wgs == 144 && after.splitting_factor == 1 && after.wgm.wgm == before.wgm.wgm && cycles == base;
  };
  auto split = config;
  split.tensile().global_split_u = 4;
  auto mapped = config;
  mapped.workgroup_mapping = 1;
  auto uniform = problem;
  uniform.uniform_summation_order = true;
  auto invalid = config;
  invalid.occupancy = 0;
  const double rejection = gemm::compute_total_latency(problem, hardware, invalid);
  std::cout << "occupancy=0 returns finite DBL_MAX: " << (std::isfinite(rejection) && rejection == refused) << "\n";
  return compare("DP", problem, config) && compare("GSU4", problem, split) && compare("WGM1", problem, mapped)
         && compare("USO", uniform, config) && rejection == refused ? 0 : 3;
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    parser.add_argument('--rocm', type=Path, default=Path('/opt/rocm'))
    args = parser.parse_args()
    stock = document(Snapshot('HEAD'), 'graph/edits/codex-review-5-origami.json')['baseline']['shared/origami']
    require(git('rev-parse', 'HEAD:shared/origami').decode().strip() == stock
            and not git('status', '--porcelain', '--', 'shared/origami'), 'use clean stock source')
    build = args.build.resolve(strict=True)
    require((build / 'liborigami.so').is_file(), 'missing shared stock build')
    runtime = args.rocm.resolve(strict=True)
    with TemporaryDirectory() as temporary:
        path = Path(temporary) / 'probe'
        subprocess.run([runtime / 'bin/amdclang++', '-std=c++17', '-D__HIP_PLATFORM_AMD__=1',
                        '-I', ROOT / 'shared/origami/include', '-I', build / 'include', '-I', runtime / 'include',
                        '-x', 'c++', '-', '-L', build, '-L', runtime / 'lib', '-lorigami', '-lamdhip64', '-o', path],
                       text=True, input=PROBE, check=True)
        subprocess.run([path], env={'LD_LIBRARY_PATH': f'{build}:{runtime}/lib', 'HIP_VISIBLE_DEVICES': '-1',
                                    'ROCR_VISIBLE_DEVICES': ''}, check=True)


if __name__ == '__main__':
    main()
