#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cover11.census [--write] [--ledger] [--jobs 2]."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import re
import subprocess

import yaml

from eval10 import census as prior
from eval10.library import CENSUS
from graph_origami.evidence import ROOT, git, parse, require, sha
from graph_origami.panel import MIXED
from perfwave9.panel import compact, save
from steer8.wave2_sample import size_class


OUT = ROOT / 'graph/cover11'
DATA = Path.home() / 'pt-data/codex-cover11'
OUTPUT = OUT / 'census.json'
PASS = 'check_serialized_release'
TYPES = 'input_or_output_type'
AUX = 'scale_aux_amax_or_gradient'


def axes(problem):
    """Resolve joint FNUZ encodings as Contractions.ProblemType.FromOriginalState does."""
    left, right = (problem.get('DataType' + side, problem['DataType']) for side in 'AB')
    for pair, operands in MIXED.items():
        if pair in (left, right):
            left, right = operands
            break
    dtype = '/'.join(prior.TYPES[code] for code in (left, right, problem['DestDataType']))
    return dtype, prior.axes(problem)[1]


def sections(raw):
    if raw.startswith(b'- {MinimumRequiredVersion:'):
        parts = raw.split(b'\n- ')
        require(len(parts) == 12 and parts[11].strip() == b'GridBased', 'unexpected legacy logic')
        problem = yaml.load(b'  ' + parts[4], Loader=yaml.CSafeLoader)
        solutions, exact = [b'\n' + re.sub(rb'\n  ', b'\n', parts[index]) for index in (5, 7)]
    else:
        problem = yaml.load(prior.section(raw, b'ProblemType'), Loader=yaml.CSafeLoader)
        solutions = prior.section(raw, b'Solutions')
        exact = prior.section(raw, b'ExactLogic') if b'\nExactLogic:\n' in raw else b''
    return problem, solutions, exact


def tiles(solutions):
    entries = solutions.split(b'\n- ')[1:]
    counts, mapping = Counter(), {}
    for entry in entries:
        fields = dict(prior.FIELDS.findall(entry))
        height, width = (int(fields[key]) for key in (b'MacroTile0', b'MacroTile1'))
        macro = prior.macro_class(height, width)
        counts[macro] += 1
        if b'SolutionIndex' in fields:
            index = int(fields[b'SolutionIndex'])
            mapping[index] = 'ambiguous-index' if index in mapping else macro
    require(entries, 'no solution entries')
    return counts, mapping


def inspect(job):
    path, item = job
    raw = (prior.BASE / path).read_bytes()
    require(sha(raw) == item['sha256'], 'unbound logic: ' + path)
    problem, solutions, exact = sections(raw)
    dtype, layout = axes(problem)
    if 'dtype' in item:
        require(prior.axes(problem) == (item['dtype'], item['layout']), 'source axes: ' + path)
    counts, mapping = tiles(solutions)
    entries = sum(counts.values())
    require(item.get('solutions', entries) == entries, 'source solution count: ' + path)
    family = path.split('/')[1]
    if family in ('GridBased', 'Equality'):
        expected = prior.reason(problem, item['dtype']) if path.startswith('gfx942/') else 'different_cu_count'
        require(exact and item['reason'] == expected, 'source classification: ' + path)
    else:
        require(not exact, 'unexpected keyed family')
    strata = Counter()
    for match in prior.KEY.finditer(exact):
        rows, cols, _, depth = map(int, match[1].split(b',')[:4])
        macro = mapping.get(int(match[2]), 'missing-index')
        strata[macro + '/' + size_class(rows, cols, depth)] += 1
    keys = sum(strata.values())
    require(keys == exact.count(b'\n- - ') == item.get('keys', keys) and strata == item.get('strata', strata),
            'source strata: ' + path)
    result = dict(family=family, reason=item['reason'], dtype=dtype, layout=layout, solutions=entries,
                  by_macro=counts, keys=keys, by_macro_size=strata)
    if family == 'StreamK':
        result['user_gsu_false'] = solutions.count(b'SupportUserGSU: false')
        result['gsu_zero'] = solutions.count(b'\n  GlobalSplitU: 0\n')
        result['metric'] = re.search(rb'\nPerfMetric: (\S+)', raw)[1].decode()
    return path, result


def totals(files):
    result = dict(files=len(files), solutions=0, exact_keys=0, file_cells=0)
    for entry in files.values():
        result['solutions'] += entry['solutions']
        result['exact_keys'] += entry['keys']
        result['file_cells'] += len(entry['by_macro_size'])
    return result


def summarize(files):
    strata, by_dtype, layouts, macros = (Counter() for _ in range(4))
    for entry in files.values():
        by_dtype[entry['dtype']] += entry['solutions']
        layouts[entry['layout']] += entry['solutions']
        macros.update(entry['by_macro'])
        for key, count in entry['by_macro_size'].items():
            strata['/'.join((entry['dtype'], entry['layout'], key))] += count
    return dict(**totals(files), solutions_by_dtype=by_dtype, solutions_by_layout=layouts,
                solutions_by_macro=macros, keys_by_stratum=strata)


def census(jobs):
    raw = prior.OUTPUT.read_bytes()
    require(sha(raw) == CENSUS, 'different baseline')
    baseline = parse(raw)
    ref = 'HEAD:' + baseline['base']
    require(git('rev-parse', ref) == baseline['tree'] == prior.TREE and
            set(git('ls-tree', '-r', '--name-only', ref).splitlines()) == baseline['files'].keys(),
            'different aquavanjaram population')
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        files = dict(pool.map(inspect, baseline['files'].items()))
    scope = {path: item for path, item in files.items() if path.startswith('gfx942/')}
    require(len(files) == 859 and len(scope) == 679 and totals(scope)['exact_keys'] == baseline['exact_keys'],
            'census population')
    reasons = {reason: totals({path: item for path, item in files.items() if item['reason'] == reason})
               for reason in baseline['reasons']}
    keep = {path: item for path, item in files.items() if item['reason'] == PASS}
    return dict(schema='cover11/source/1', baseline_sha256=CENSUS, tree=prior.TREE, files=files,
                all=totals(files), gfx942=totals(scope), by_first_reason=reasons, screened=summarize(keep),
                units='Solutions are YAML entries before deduplication. Exact keys count per file. No key, no size. '
                      'A/B/D use resolved mixed pairs. Macro and K/max(M,N) bins as in eval10.census. '
                      'This is a source gate, not a count of eligible, timed or traffic-weighted cases.')


def ledger(kind, path, summary, **details):
    record = dict(kind='cover11-' + kind, summary=summary, artifact=str(path.relative_to(ROOT)),
                  sha256=sha(path.read_bytes()), **details)
    subprocess.run([ROOT / 'orchestration/bin/ptq', 'ledger-add', compact(record).decode()], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = census(args.jobs)
    raw = compact(result)
    save(OUTPUT, raw, args.write)
    print(sha(raw), len(raw), result['all'], result['gfx942'])
    print(result['by_first_reason'])
    if args.ledger:
        ledger('baseline', OUTPUT, 'L source gate, unweighted. Counts before serialization; no timing.',
               **{key: result[key] for key in ('tree', 'all', 'gfx942', 'by_first_reason', 'screened')})


if __name__ == '__main__':
    main()
