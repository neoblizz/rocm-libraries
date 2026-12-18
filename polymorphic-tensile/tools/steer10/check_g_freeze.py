#!/usr/bin/env python3
"""Usage: python3 -B tools/steer10/check_g_freeze.py FREEZE_REF [E_FREEZE_REF] [HELD_NAME]

Steering's read-only check of ga3-10's panel G forecast (D11) at FREEZE_REF against the E freeze
(default c7a432d1b9e): (1) no file under polymorphic-tensile/tools or the ga3-10 graph folder that existed at the
E freeze was modified or deleted (additions only); (2) held-g.json inherits the E freeze and carries the same adapter,
native, sources, profiles, constants, graph, rate, stock, ext and refill fields as held-e.json; (3) Fp+M is pure
composition: in every row and arm, cycles[Fp+M] - cycles[Fp] == cycles[F2+GA3] - cycles[F2], and every inherited
method keeps its slot; (4) counts per cell. HELD_NAME defaults to held-g.json (use held-l.json for panel L).
Reads git objects only.
"""
import json
import subprocess
import sys
from collections import Counter

ROOT = 'polymorphic-tensile/'


def git(*args):
    return subprocess.run(['git', *args], check=True, capture_output=True).stdout


def load(ref, path):
    return json.loads(git('show', f'{ref}:{ROOT}{path}'))


def main():
    ref = sys.argv[1]
    base = sys.argv[2] if len(sys.argv) > 2 else 'c7a432d1b9e'
    name = sys.argv[3] if len(sys.argv) > 3 else 'held-g.json'
    changes = git('diff', '--name-status', '--no-renames', base, ref, '--',
                  f':(top){ROOT}tools', f':(top){ROOT}graph/ga3-10').decode().splitlines()
    bad = [line for line in changes if not line.startswith('A\t')]
    print(f'files changed under tools/ and graph/ga3-10 since {base}: {len(changes)}; non-additions: {len(bad)}')
    for line in bad:
        print('  ', line)
    e, g = load(base, 'graph/ga3-10/held-e.json'), load(ref, 'graph/ga3-10/' + name)
    same = ('adapter', 'native', 'sources', 'profiles', 'constants_sha256', 'graph_sha256', 'rate', 'stock', 'ext',
            'refill', 'decoder', 'units', 'reference_ghz', 'term')
    diff = [k for k in same if e.get(k) != g.get(k)]
    print(f"inherited {g.get('inherited')}; fields differing from held-e: {diff or 'none'}")
    methods = g['methods']
    print('methods', methods)
    inherited = e['methods'][:-1]
    slots_ok = methods[:len(inherited)] == inherited and methods[-2:] == ['Fp+M', 'zero']
    i_fp, i_f2, i_f2m, i_fpm = (methods.index(m) for m in ('Fp', 'F2', 'F2+GA3', 'Fp+M'))
    bad_rows, movers, cells = [], Counter(), Counter()
    for case, row in g['rows'].items():
        cells[(row.get('ga'), row['natural'], row['parts'])] += 1
        for arm, cyc in row['cycles'].items():
            if len(cyc) != len(methods) - 1 or abs((cyc[i_fpm] - cyc[i_fp]) - (cyc[i_f2m] - cyc[i_f2])) > 1e-6:
                bad_rows.append((case, arm))
        edit = row['delta_pct']['gsu_strict']['edit']
        if edit[i_f2m] != edit[i_f2]:
            movers[(row.get('ga'), row['natural'], row['parts'])] += 1
        if (edit[i_fpm] != edit[i_fp]) != (edit[i_f2m] != edit[i_f2]):
            bad_rows.append((case, 'mover sets differ'))
    print(f'inherited slots kept: {slots_ok}; composition violations: {len(bad_rows)} {bad_rows[:3]}')
    print('rows per (ga, natural, parts):', dict(sorted(cells.items())), 'total', sum(cells.values()))
    print('M price movers per (ga, natural, parts):', dict(sorted(movers.items())), 'total', sum(movers.values()))


if __name__ == '__main__':
    main()
