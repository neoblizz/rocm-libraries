"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/eval12/test_forecast.py"""

from copy import deepcopy

import pytest

from eval12 import forecast, release, timed
from eval12.history import path
from graph_origami.evidence import parse
from perfwave9.worker import partition


@pytest.fixture(scope='module')
def removal():
    cases = parse(path('SG', 'prices.json').read_bytes())['rows']
    jobs = parse(path('SG', 'jobs.json').read_bytes())['jobs']
    row = next(row for row in parse(path('SG', 'plan.json').read_bytes())['rows']
               if row['natural'] > 1 and row['ga'] == 3)
    return row, cases[row['id']], jobs[row['id']]


@pytest.mark.parametrize('field', ['uid', 'problem', 'body', 'packets_sha256', 'ga', 'natural', 'parts',
                                   'default', 'path', 'predicted_delta'])
def test_missing_is_not_zero(removal, field):
    row, item, job = removal
    assert 'clip' not in release.project('SG', row, item, job)
    with pytest.raises(ValueError):
        forecast.check_price(row, dict(item, **{field: None}), job, False)


@pytest.mark.parametrize('value', [float('nan'), 0, -1, True, None, 1111.0])
def test_exact_ratio_required(removal, value):
    row, item, job = removal
    wrong = deepcopy(item)
    wrong['cycles']['T']['Fp8'] = value
    with pytest.raises(ValueError):
        forecast.check_price(row, wrong, job, False)


def test_s_only_admits_no_t_endpoint(removal):
    row, item, job = removal
    result = {key: item[key] for key in ('uid', 'body', 'problem', 'packets_sha256')}
    result.update(s_f0_cycles=262144, s_f0_us=262144 / 2100, long_ga3=True)
    forecast.check_price(row, result, job, True)
    for update in [{'t_f0_cycles': 1}, {'long_ga3': False}]:
        with pytest.raises(ValueError):
            forecast.check_price(row, dict(result, **update), job, True)


def test_timing_reuses_jobs_and_separates_probes():
    source = parse(path('ST', 'jobs.json').read_bytes())
    result = timed.config_for('ST', source)
    for gpu, shard in partition(result['jobs'], range(8)).items():
        wires = set()
        for batch in shard.values():
            for case in batch:
                job = source['jobs'][case]
                assert result['jobs'][case] == dict(job, forced_gpu=gpu)
                assert job['forced_gpu'] >= 4
                wires.add(job['wire'])
        assert wires == {'x4m' if gpu == 7 else 'x3s'}
