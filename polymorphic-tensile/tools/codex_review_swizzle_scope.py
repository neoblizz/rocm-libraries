#!/usr/bin/env python3
"""Usage: codex_review_swizzle_scope.py 387f4c285c2. Inspect tracked asm_full logic, not binary outputs."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re
import subprocess

from codex_review_evidence import ROOT
from codex_review_queue import require
from logic_param_stats import DEFAULT_LOGIC_ROOT, _parse_new


def scan(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).splitlines()


def swizzled(revision):
    logic = str(DEFAULT_LOGIC_ROOT.relative_to(ROOT))
    commit, = scan('git', 'rev-parse', '--verify', '--end-of-options', revision + '^{commit}')
    subprocess.run(['git', 'diff', '--quiet', commit, '--', logic], cwd=ROOT, check=True)
    tracked = set(scan('git', 'ls-tree', '-r', '--name-only', commit, '--', logic))
    files = set(scan('rg', '--files', '--no-config', '--hidden', '--no-ignore', logic))
    require(tracked == files and len(files) == 3490, 'logic coverage')
    flags = defaultdict(list)
    for entry in scan('rg', '--no-config', '-j', '1', '--hidden', '--no-ignore', '-n', 'SwizzleTensor[AB]', logic):
        path, number, line = entry.split(':', 2)
        field = re.fullmatch(r'\s*(?:- )?SwizzleTensor([AB]): (true|false)', line)
        require(path in files and field, (path, number, line[:80]))
        if field[2] == 'true':
            flags[path].append(field[1])
    require(len(flags) == 49, 'unexpected swizzled file count')
    print(len(files), 'logic files;', len(flags), 'swizzled;', Counter(''.join(sorted(arms)) for arms in flags.values()))
    for path, arms in sorted(flags.items()):
        yield ROOT / path, Path(path).relative_to(logic).parts[0], arms


def classify(path, arms):
    problem, defaults, solutions = {}, {}, []
    fields = 'SolutionIndex CustomKernelName GlobalSplitU StreamK TileProcessingStrategy UseSubtileImpl TDMInst'.split()

    def collect(state, explicit):
        require('SolutionIndex' in explicit, 'missing solution index')
        solutions.append({field: state[field] for field in fields if field in state})

    with path.open() as source:
        _parse_new(source, problem, defaults, collect)
    require(sorted(arms) == [side for side in 'AB' if problem['SwizzleTensor' + side] == 'true'], path.name)
    indices = {int(state['SolutionIndex']) for state in solutions}
    require(len(indices) == len(solutions) == len(scan('rg', '--no-config', '^- SolutionIndex:', str(path))), path.name)
    for state in solutions:
        if not defaults:
            require(state['CustomKernelName'].startswith('rocke_') and all(problem['MXBlock' + side] == '32'
                    for side in arms), state)
            yield 'custom MX'
            continue
        require(int(state['TDMInst']) == 0 and state['UseSubtileImpl'] in ('true', 'false'), state)
        if 'StreamK' in state:
            require(state['StreamK'] == '0' and 'TileProcessingStrategy' not in state, state)
        else:
            require(state['TileProcessingStrategy'] in ('None', 'DataParallel', 'StreamK'), state)
        persistent = state.get('TileProcessingStrategy', 'None') != 'None'
        split = int(state['GlobalSplitU'])
        require((split == 0) == persistent, state)
        scaled = all(int(problem.get('MXBlock' + side, 0)) > 0 for side in arms)
        subtile = state['UseSubtileImpl'] == 'true'
        if persistent and not subtile and not scaled:
            raise ValueError((path.name, state['SolutionIndex'], 'plain swizzled GSU0'))
        yield ('subtile ' if subtile else 'classic ') + ('MX ' if scaled else 'plain ') + (
            'GSU0' if persistent else 'auto' if split == -1 else 'positive')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    args = parser.parse_args()
    groups = defaultdict(Counter)
    for path, arch, arms in swizzled(args.revision):
        groups[arch].update(classify(path, arms))
    for arch, counts in sorted(groups.items()):
        print(arch, sum(counts.values()), dict(counts))


if __name__ == '__main__':
    main()
