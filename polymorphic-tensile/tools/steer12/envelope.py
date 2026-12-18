#!/usr/bin/env python3
"""Usage (from polymorphic-tensile/): python3 -B tools/steer12/envelope.py [--census REF] [--coverage REF] [--slurm REF|none]

Steering's coverage envelope for the phase-12 verdict: cov12's residual census (graph/codex-cov12/residual-census.json,
the 716 files uncovered at its time, each with a first reason) minus the files that sweep12p's coverage
(graph/codex-sweep12p/coverage.json:files) now counts as covered. Prints the covered count, the files covered since
the census by their old reason, and the uncovered files by first reason, grouped as in notes/claude-steer-12.md.
Since S53 the covered set is the union with sweep12s's graph/codex-sweep12s/coverage.json:files (Slurm first passes);
--slurm none reproduces the pool-only count of S42.
Read-only; git objects only."""
import argparse
import collections
import json
import subprocess

GROUPS = [
    ('FreeSize, never the exact incumbent', lambda r: r == 'free_size_no_exact_incumbent'),
    ('different CU count', lambda r: r == 'different_cu_count'),
    ('Stream-K not static', lambda r: r == 'stream_k_not_static'),
    ('side outputs', lambda r: r in ('unbound_fp8_amax', 'unbound_auxiliary_E', 'unbound_fp8_gradient_B',
                                     'unbound_X3_additional_output', 'unbound_gradient_A', 'unbound_gradient_B',
                                     'unbound_gradient_D', 'unbound_fp8_E')),
    ('other ABI', lambda r: r in ('unbound_converted_mfma_type', 'unbound_c32', 'unbound_c64',
                                  'unbound_not_strided_dense', 'unbound_int8_dest')),
    ('unreleased', lambda r: r.startswith('unreleased_')),
    ('experimental selector', lambda r: r == 'experimental_selector'),
    ('exhausted', lambda r: r == 'exhausted'),
    ('X3 Equality, no matcher', lambda r: r == 'no_released_X3_Equality_matcher'),
    ('others', lambda r: True),
]


def show(ref, path):
    return json.loads(subprocess.run(['git', 'show', f'{ref}:polymorphic-tensile/{path}'], capture_output=True,
                                     text=True, check=True).stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--census', default='origin/pt/codex-cov12')
    ap.add_argument('--coverage', default='origin/pt/codex-sweep12p')
    ap.add_argument('--slurm', default='origin/pt/codex-sweep12s')
    a = ap.parse_args()
    census = show(a.census, 'graph/codex-cov12/residual-census.json')
    coverage = show(a.coverage, 'graph/codex-sweep12p/coverage.json')
    pool = set(coverage['files'])
    slurm = set() if a.slurm == 'none' else set(show(a.slurm, 'graph/codex-sweep12s/coverage.json')['files'])
    covered = pool | slurm
    print(f'pool files {len(pool)}, Slurm files {len(slurm)}, union {len(covered)}, Slurm only {len(slurm - pool)}')
    since, left = collections.Counter(), collections.Counter()
    for path, entry in census['files'].items():
        (since if path in covered else left)[entry['first_reason']] += 1
    print(f"population {census['population']}; covered now {len(covered)} (census covered {census['covered']}, "
          f"covered since census {sum(since.values())}: {dict(since)})")
    print(f'uncovered now {sum(left.values())}')
    remaining = dict(left)
    for name, test in GROUPS:
        cell = {r: n for r, n in remaining.items() if test(r)}
        for r in cell:
            del remaining[r]
        print(f'  {name}: {sum(cell.values())} {dict(sorted(cell.items(), key=lambda x: -x[1]))}')
    print('  required CUs (census):', census['by_required_cus'])


if __name__ == '__main__':
    main()
