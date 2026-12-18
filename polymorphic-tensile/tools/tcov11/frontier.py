#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.frontier [--write --ledger]."""

import argparse
from collections import Counter, defaultdict

from eval10 import strata
from graph_origami.evidence import parse, require, sha, verified
from perfwave9.panel import compact, save
from tcov11 import census, coverage, supply


TARGET = census.OUT / 'frontier.json'
FAMILIES = {
    'mixed': {'mixed_half'},
    'equality': {'fp8_equality_matching_ABI', 'fp8_equality_other_ABI'},
    'side': {'fp8_E', 'auxiliary_E', 'gradient_A', 'gradient_B', 'gradient_D', 'fp8_amax', 'fp8_gradient_B'},
    'epilogue': {'different_epilogue_abi'},
    'double': {'f64'},
    'other': {'c32', 'c64', 'converted_mfma_type', 'int8_dest', 'not_strided_dense'},
}


def candidates(path, item, blocked):
    raw = (census.prior.BASE / path).read_bytes()
    require(sha(raw) == item['source'], 'changed source')
    problem, entries, exact = census.sections(raw)
    kernels = supply.states(raw, entries)
    matches = []
    for match in census.prior.KEY.finditer(exact):
        key = tuple(map(int, match[1].split(b',')))
        index = int(match[2])
        states = kernels[index]
        if len(states) == 1 and supply.reason(states[0], key, blocked) == 'possible':
            matches.append((key, index, states[0]))
    return problem, matches


def screen():
    files = parse(verified(census.RESIDUAL, supply.T0))['files']
    raw = verified(supply.TARGET, coverage.STAGE)
    prior = parse(raw)['files']
    blocked = supply.history()
    result, totals = {}, defaultdict(Counter)
    for path, item in files.items():
        groups = [key for key, kinds in FAMILIES.items() if item['class_name'] in kinds]
        if not groups:
            require(item['class_name'] in ('serialized_equality', 'explicit_mixed_FN'), 'unknown population')
            continue
        group, = groups
        problem, options = candidates(path, item, blocked)
        initial = prior[path]['reasons'].get('possible', 0)
        require(len(options) == initial, 'source screen drift')
        possible = [dict(shape=key, index=index, mi=state['mi'], mode=state['mode'], user_gsu=state['user'])
                    for key, index, state in options if 8 * key[0] * key[1] <= strata.SPACE]
        storage = [problem.get('DataType' + side, problem['DataType']) for side in 'AB']
        mac = [problem.get('MacDataType' + side, problem['DataType']) for side in 'AB']
        result[path] = dict(group=group, storage_fields=storage, mac_fields=mac, initial=initial,
                            logical_workspace=initial - len(possible), possible=possible)
        totals[group].update(files=1, keys=item['keys'], possible_files=int(bool(possible)), possible=len(possible),
                             at_source=initial, logical_workspace=initial - len(possible))
    require(len(result) == 205 and totals['mixed']['files'] == 32, 'incomplete remainder')
    return dict(schema='tcov11/frontier/1', supply_sha256=sha(raw), groups=totals, files=result,
                units='Source prefilter only; assumes at least two FP32 planes. Raw type fields before joint-enum '
                      'expansion. Never a proof of serialization, eligibility, or dispatch.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    data = screen()
    save(TARGET, compact(data), args.write)
    print(sha(compact(data)), data['groups'])
    if args.ledger:
        census.ledger('frontier', TARGET, data['units'], groups=data['groups'])
