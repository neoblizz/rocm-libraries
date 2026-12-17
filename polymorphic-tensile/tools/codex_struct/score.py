#!/usr/bin/env python3
"""Usage: python3 tools/codex_struct/score.py [--write] — verify and score the frozen paired trials."""

import argparse
from datetime import datetime
from functools import cache
import subprocess

import device
import freeze
import identify
import stats
from panel import CASES, EDITS, HERE, OUT, ROOT, digest, encode, publish, require


FREEZE = '219c57353ff401c6f136b2efba679284d4e7f65b'
ACQUISITION = 'cc8990e3b50bd5c53e61d3e603c0e3902ead8d88'
HELD = EDITS / 'codex-struct-heldout.json'
SCORE = OUT / 'scores.json'


def revision_dates(revision):
    dates = subprocess.check_output(['git', 'show', '-s', '--format=%aI %cI', revision], cwd=ROOT, text=True)
    return tuple(map(datetime.fromisoformat, dates.split()))


@cache
def prefills(size):
    return {digest(bytes([byte]) * size) for byte in (0, 0x55, 0xff)}


def verify_start(raw, batch, stage, run, after, before):
    lines = raw.decode('ascii').splitlines()
    marker, label, mode, commit, stamp = lines[0].split()
    require((marker, label, mode, commit) == ('RUN', batch, stage, run), 'unregistered acquisition')
    start = datetime.fromisoformat(stamp)
    require(start.tzinfo and after < start < before, 'acquisition chronology')
    sizes = {case.name: 2 * case.rows * case.cols for case in CASES if case.name in device.BATCHES[batch]}
    for line in lines:
        if line.startswith('GATE '):
            _, name, _, _, _, _, _, checksum = line.split()
            require(name in sizes and checksum not in prefills(sizes[name]), 'unknown gate or unchanged prefill')
    return start


def chronology():
    chain = (device.PRIOR_COMMIT, freeze.ID_RUN, freeze.ID_REV, FREEZE, ACQUISITION, 'HEAD')
    for older, newer in zip(chain, chain[1:]):
        subprocess.run(['git', 'merge-base', '--is-ancestor', older, newer], cwd=ROOT, check=True)
    times = {}
    for run, archive, batches in ((freeze.ID_RUN, freeze.ID_REV, ('id',)),
                                  (FREEZE, ACQUISITION, tuple(device.BATCHES)[1:])):
        previous, publication = max(revision_dates(run)), min(revision_dates(archive))
        for batch in batches:
            times[batch] = {}
            for stage in ('gate', 'measure'):
                raw = device.committed(device.RAW / f'{batch}-{stage}.txt', archive)
                previous = verify_start(raw, batch, stage, run, previous, publication)
                times[batch][stage] = previous.isoformat()
    require(set(times) == set(device.BATCHES), 'unbound acquisition')
    return times


def locked_forecast():
    device.committed(HERE / 'freeze.py', FREEZE)
    identification, forecasts = freeze.assemble()
    for path, record in ((freeze.ID_RECORD, identification), (device.FROZEN, forecasts)):
        require(encode(record) == device.committed(path, FREEZE), 'changed freeze')
    return forecasts


def held_out():
    times = chronology()
    frozen = locked_forecast()
    cases = frozen['predictions']
    require(list(cases) == [case.name for case in CASES if case.role == 'test'], 'incorrect test frame')
    prior = device.priors()['predictions']
    rows, evidence = {}, {}
    for batch in device.BATCHES:
        if batch == 'id':
            continue
        receipt = device.archived(batch, ACQUISITION)
        require(receipt['commit'] == FREEZE and receipt['start'] == times[batch]['measure'],
                'unregistered acquisition')
        timed = device.RAW / f'{batch}-measure.txt'
        series = receipt.pop('series')
        evidence[batch] = dict(gate_start=times[batch]['gate'], **receipt)
        lines = timed.read_text().splitlines()
        for name, blocks in series.items():
            case = cases[name]
            require(name not in rows and case['trial_batch'] == batch and case['role'] == 'test', 'trial mismatch')
            prediction = case['prediction']
            reduced = identify.reduce_blocks(blocks)
            first = next(index for index, line in enumerate(lines, 1) if line.startswith(f'BIND {name} 0 '))
            last = next(index for index, line in enumerate(lines, 1) if line.startswith(f'END {name} '))
            prices = dict(model=prediction['delta_pct'], zero=0., prior=prior[name]['prediction']['delta_pct'],
                          **prediction['controls_pct'])
            row = {key: case[key] for key in ('family', 'index', 'uid', 'symbol_sha256', 'problem', 'trigger',
                                              'edit', 'edge_ids', 'trial_batch')}
            rows[name] = dict(**row, evidence=f'{timed.relative_to(ROOT)}:{first}-{last}',
                              groups=case['arms'][0]['regime']['groups'], prices=prices,
                              contributions_pp=prediction['contributions_pp'],
                              measured_delta=reduced.pop('delta_pct'), **reduced)
    require(list(rows) == list(cases), 'incomplete support')
    return dict(schema='codex-struct/heldout/1', forecast=FREEZE, measurement=ACQUISITION,
                overlay='graph/edits/codex-struct-frozen.json:overlay', forecast_sha256=digest(encode(frozen)),
                regime=frozen['regime'], unit='100 * (edit/reference - 1), positive slower',
                batches=evidence, edits=rows)


def score():
    record = held_out()
    results = stats.evaluate(record['edits'])
    if all(row['retained'] for row in record['edits'].values()):
        require(encode(results['primary']) == encode(results['all_valid']), 'mask mismatch')
        results['all_valid'] = dict(identical_to='primary', excluded=[])
    return record, dict(schema='codex-struct/score/1', heldout_sha256=digest(encode(record)),
                        statistic='median per-problem absolute natural log ratio error', seed=stats.SEED,
                        paired_resamples=stats.DRAWS, interval='2.5 and 97.5 linear percentiles, paired median gaps',
                        rank='midrank Spearman; rank intervals omit constant resamples only', **results)


def report(record, scores):
    print('case      price  p3   measured    SD   nulls      before after (us)')
    for name, row in record['edits'].items():
        print(f'{name:4}', *(f'{value:7.2f}' for value in (row['prices']['model'], row['prices']['p3'],
                                                           row['measured_delta'], row['sd_pp'], *row['null_pct'],
                                                           *row['median_us'])))
    print('panel        model    zero       gap      lo      hi      rho       p3      equal pin gap')
    for label, panel in scores['primary']['panels'].items():
        prices = panel['problems']
        model = prices['model']
        print(f'{label:10}', *(f'{value:8.5f}' for value in (model['median'], prices['zero']['median'],
                                                             model['gap_vs_zero'], *model['gap_ci'],
                                                             model['rank']['spearman'], prices['p3']['median'],
                                                             panel['equal_pin']['model']['gap_vs_zero'])))
    print(scores['primary']['decision'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    options = parser.parse_args()
    held, summary = score()
    publish(HELD, held, options.write)
    publish(SCORE, summary, options.write)
    report(held, summary)
