"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.w2_graph --write|--check. W2 directions, no device."""

import argparse
from pathlib import Path

from cpu11 import forecast, supply, w2, wire
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified


EDIT = forecast.EDIT_PATH.with_name('codex-cpu11-w-linux.json')
READER = '410a0f6dbe327315df7dbbbc02f4222886d018d9'
DISCOVERY = '5334d0c7f77b83724c9dabe9f7418dba73dd4454'
EVENTS = dict(SQ_INSTS_VALU='valu_instructions', GL2C_MISS='l2_miss_bytes', GL2C_EA_RDREQ='dram_read_bytes')


def project(case, job, price):
    require(case['id'] == job['id'] == price['id'] and job['image'] == price['image'] and
            case['code'] == price['code'] and price['command_sha256'] == sha(encode(job)), 'different W2 command')
    waves = case['grid'] * (case['threads'] // 32)
    directions = {}
    for pair in wire.PAIRS:
        work = price['contrasts'][pair]['delta_work']
        require(work['valu_instructions'] == (-33 * waves if pair in ('B/N', 'J/H', 'J/G') else 0),
                'different decoded WGM work')
        directions[pair] = dict(SQ_WAVES=0, **{name: int(work[field] > 0) - int(work[field] < 0)
                                                for name, field in EVENTS.items()})
    return dict(code=case['code'], image=job['image'], wave32_per_launch=waves, signs=directions)


def prediction():
    plan, cases, _ = w2.inputs()
    record = parse(verified(forecast.EDIT_PATH, w2.FREEZE))
    prices = map(parse, verified(forecast.PRICES, w2.FREEZE).splitlines())
    signs = {case['id']: project(case, job, price)
             for case, job, price in zip(cases.values(), plan['jobs'], prices, strict=True)}
    git('merge-base', '--is-ancestor', DISCOVERY, 'origin/pt/codex-burst11')
    names = supply.blob(DISCOVERY, 'graph/burst11/gfx1201-counters.txt')
    require({*EVENTS, 'SQ_WAVES', 'GL2C_HIT'} <= set(names.decode().splitlines()), 'events missing at discovery')
    record['regime'].update(platform='native Linux ROCm 7.1, 9070 XT; not the workstation',
                            discovery=DISCOVERY, listed_sha256=sha(names), freeze=w2.FREEZE)
    record['predicted_delta'].update(counter_signs=signs, projected_from=EVENTS,
                                     meaning='Directions only. Zero means no modeled shift, not a zero raw count. '
                                             'No operand filter, event-to-byte conversion or clock calibration.')
    record['protocol'].update(counters='Separate from events. 760 dispatches, ordinals 45:760:5; raw sums once. '
                                       'Two passes. Require same sign and larger absolute shift than each of '
                                       'U/N, G/N and J/B on both. Otherwise inconclusive.',
                              scope='Four exposed controls only; no pricing, pooling or transfer.')
    for module in (w2, w2.contrast, wire):
        path = Path(module.__file__)
        record['evidence'][str(path.relative_to(ROOT))] = sha(verified(path, READER))
    record['evidence'][str(forecast.EDIT_PATH.relative_to(ROOT))] = sha(verified(forecast.EDIT_PATH, w2.FREEZE))
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    write = parser.parse_args().write
    publish(EDIT, encode(prediction()), write)
    forecast.freeze([EDIT], write)
