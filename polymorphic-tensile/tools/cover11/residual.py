#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cover11.residual [--write --ledger]. Source counts only."""

import argparse
from collections import Counter, defaultdict

from cover11 import census
from graph_origami.evidence import parse, require, sha, verified
from perfwave9.panel import compact, save


WAVE = '8e5efbf466e9b4bff7621bff256de0ed9e5f4d12'


def category(entry, problem):
    if entry['reason'] == census.AUX:
        if problem.get('Gradient') and problem.get('UseBias') and problem.get('BiasSrc') == 'B' and not problem.get('UseE'):
            return 'bias_gradient_B'
        return 'other_gradient_or_E'
    if entry['family'] == 'Equality':
        return 'equality'
    if entry['dtype'].startswith(('c32/', 'c64/')):
        return 'complex'
    if entry['dtype'] == 'f64/f64/f64':
        return 'double'
    if problem.get('OutputAmaxD'):
        return 'amax'
    pair = census.MIXED.get(problem['DataType'])
    if pair and all(problem.get('DataType' + side) == problem.get('MacDataType' + side) == operand
                    for side, operand in zip('AB', pair, strict=True)):
        return 'explicit_mixed_mac_equals_storage'
    return 'other_typed_grid'


def residual():
    current = verified(census.OUTPUT, WAVE)
    base = verified(census.prior.OUTPUT, WAVE)
    catalog = parse(current)
    require(sha(base) == catalog['baseline_sha256'] == census.CENSUS, 'changed census')
    hashes = parse(base)['files']
    files = catalog['files']
    selected, signatures = {}, {}
    for extension in ('x1', 'x2v', 'x2i'):
        raw = verified(census.OUT / (extension + '-exclusions.json'), WAVE)
        report = parse(raw)
        require(report['extension'] == extension and report['source'] == sha(current), 'unbound exclusion')
        signatures[extension] = sha(raw)
        added = {}
        for release in report['releases'].values():
            for table in release['tables'].values():
                path = 'gfx942/GridBased/' + table['file']
                entry = files[path]
                require(path not in selected and path not in added and entry['reason'] == census.TYPES
                        and hashes[path]['sha256'] == table['source'] and entry['solutions'] == table['kernels']
                        and entry['keys'] == table['keys'], 'duplicate or inconsistent typed directory')
                added[path] = entry
        require(all(report['totals'][key] == count for key, count in census.totals(added).items()), 'increment drift')
        selected.update(added)
    remaining, groups = {}, defaultdict(dict)
    for path, entry in files.items():
        if path in selected or entry['reason'] not in (census.TYPES, census.AUX):
            continue
        raw = (census.prior.BASE / path).read_bytes()
        require(sha(raw) == hashes[path]['sha256'], 'changed source')
        problem, _, _ = census.sections(raw)
        require(census.axes(problem) == (entry['dtype'], entry['layout']), 'source axes drift')
        name = category(entry, problem)
        remaining[path] = name
        groups[name][path] = entry
    after = {}
    for reason in (census.TYPES, census.AUX):
        before = Counter(catalog['by_first_reason'][reason])
        removed = census.totals({path: entry for path, entry in selected.items() if entry['reason'] == reason})
        left = census.totals({path: files[path] for path in remaining if files[path]['reason'] == reason})
        require(Counter(removed) + Counter(left) == before, 'first-refusal accounting')
        after[reason] = dict(before=before, admitted=removed, remaining=left)
    return dict(schema='cover11/residual/1', pin=WAVE, census_sha256=sha(current), proof_ledgers=signatures,
                counts=after, groups={name: census.totals(group) for name, group in groups.items()}, files=remaining,
                units='Unweighted source rows after E21 ABI admission, before schedule, problem and history guards.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    target = census.OUT / 'e21-residual.json'
    data = residual()
    save(target, compact(data), args.write)
    print(sha(compact(data)), data['groups'])
    if args.ledger:
        census.ledger('e21-residual', target, data['units'], counts=data['counts'], groups=data['groups'])
