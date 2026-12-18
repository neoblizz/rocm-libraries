#!/usr/bin/env python3
"""Usage: python3 -B polymorphic-tensile/tools/review13_e4.py --previews DIR.

Independent checks for the four exposed E4 keys. No CLI or runner imports.
"""

import argparse
import json
from pathlib import Path

from review13_apply import checksum
from review13_e3 import check_protocol, digest, grid, observation, parse, require, sha
from review13_e3r import BASE


PRODUCT = '32a5273a57dfda4d5f5e42f76e9a8b9afa03a5ab'
KEYS = (21, 184, 234, 292)
PRIOR = Path.home() / 'pt-data/codex-p13-cli/e3/attempt2/evidence/bundle'


def selected():
    panel, bench, _ = check_protocol(PRIOR, BASE)
    rows = {}
    for index, loaded, split in zip(KEYS, (334, 15943, 76, 6144), (3, 2, 2, 2), strict=True):
        identifier = bench['order'][index]
        case = bench['cases'][identifier]
        edit = case['edit']
        require(edit['id'] == panel[index]['edit_id'] == identifier and
                case['solution_index'] == loaded and case['solution_uid'] == edit['solution_id'] and
                edit['param'] == 'GlobalSplitU' and edit['from'] == split and edit['to'] == 1 and
                'AutoGSU' in edit['derived_changes'] and case['source']['tensilelite_git'] == PRODUCT and
                case['stage_digests']['S'] == case['stage_digests']['T'] == [sha(case['kernel_name'].encode())],
                'different exposed edit')
        rows[index] = case, panel[index]['plan_sha256']
    return rows


def rank(report, case, plan):
    require(report['inputs']['plan'] == plan and report['source'] == case['source'] and
            report['ranking'][0] == case['edit']['id'] and not report['include_additions'], 'rank or input drift')
    candidate, = [item for item in report['candidates'] if item['edit']['id'] == report['ranking'][0]]
    require(candidate['edit'] == case['edit'], 'different rank-1 payload')


def dispatch(case, arm):
    require(arm in ('S', 'T'), 'unknown arm')
    count = grid(case) * (case['edit']['from'] if arm == 'S' else 1)
    return [count, 1, 1, case['threads'], 1, 1, 0, 0]


def verified(case, record, logs):
    require(record['verifier'] == 'bench' and record['repeats'] == 5 and record['bitwise_ok'] is None and
            record['noise_floor_pct'] == 1 and record['edit_id'] == case['edit']['id'] and
            record['argv'] == case['argv'] and record['provenance']['git_sha'] == PRODUCT and
            all(record[name] == case[name] for name in ('key', 'solution_index', 'solution_uid',
                                                       'solution_name', 'kernel_name')), 'verification binding')
    bias_off = None if case['key']['bias_vector'] else 'bf16_r'
    times = [parse(raw, command, case['solution_uid'], case['stage_digests'][arm], bias_off_type=bias_off)
             for raw, command, arm in zip(logs, case['argv'], 'ST' * 5, strict=True)]
    result = observation(times)
    require(times == [pair[arm] for pair in record['pairs_us'] for arm in 'ST'] and
            all(record[name] == value for name, value in result.items()), 'wrong timing or decision')
    return result


def expected_row(record):
    uid = 0
    for digit in record['solution_uid'][2:]:
        uid = uid * 62 + '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'.index(digit)
    fields = ('solution_index', 'kernel_name', 'solution_name', 'verifier', 's_median_us',
              't_median_us', 'noise_floor_pct', 'dispersion_log', 'bitwise_ok')
    row = dict(schema_version=1, git_version=PRODUCT, **record['key'], required_workspace=256 << 20,
               us=record['t_median_us'], overlay_schema=1, solution_uid=uid, gsu=1, wgm=None,
               verify_sha256=digest(record), **record['provenance'], **{name: record[name] for name in fields})
    cells = {name: '' if value is None else str(value) for name, value in row.items()}
    cells['bitwise_ok'] = 'null'
    row['overlay_checksum'] = cells['overlay_checksum'] = checksum(cells)
    return row, cells


def delivery(record, emitted, cache):
    """Check both directions even when there are no emitted rows to exercise."""
    if record['decision'] != 'win':
        require(not emitted and cache is None, 'unexpected delivery')
        return
    expected, cells = expected_row(record)
    require(digest(emitted) == digest([expected]) and cache is not None, 'lost win or wrong emitted record')
    header, body = cache.decode().splitlines()
    names = header.strip().split(',')
    require(len(names) == len(cells) and dict(zip(names, body.split(','), strict=True)) == cells,
            'wrong on-disk overlay')


def previews(directory):
    for index, (case, plan) in selected().items():
        raw = (directory / f'{index:03}.13.json').read_bytes()
        require(raw == (directory / f'{index:03}.37.json').read_bytes(), 'seed drift')
        report = json.loads(raw)
        rank(report, case, plan)
        require(not report['verification'] and not report['emitted'] and len(report['previews']) == 1 and
                report['previews'][0]['edit_id'] == case['edit']['id'], 'not a single preview')
        print(index, 'rank-1 removal, preview only', sha(raw), 'expected X',
              [dispatch(case, arm)[0] for arm in 'ST'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previews', type=Path, required=True)
    previews(parser.parse_args().previews)
