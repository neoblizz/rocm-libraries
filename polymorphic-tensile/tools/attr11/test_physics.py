"""Usage: python3 -m pytest -q tools/attr11/test_physics.py (PYTHONPATH=tools)."""

import math

import pytest

from attr11 import physics


def test_fabric_sizes_and_impossible_mixes():
    assert physics.fabric('R', [0] * 4 + [7, 2, 3, 0]) == 128 * 2 + 32 * 3 + 64 * 2
    assert physics.fabric('W', [0] * 6 + [7, 3]) == 64 * 3 + 32 * 4
    assert physics.fabric('R', [0] * 4 + [4, 2, 3, 0]) is None
    assert physics.fabric('W', [0] * 6 + [2, 3]) is None


def test_pair_first_and_ga2_post():
    def stage(count):
        return [0, 0, 0, 0, count, 0, 0, count, 100]

    visits = [{'S': stage(left), 'T': stage(right), 'Tp': stage(2)} for left, right in
              [(1, 10), (35, 9), (2, 12)] * 2]
    result = physics.traffic_terms('R', visits, True)
    assert result['change'][:4] == [22, 11, 11, 9]
    assert result['sizes'] == {'S': 128, 'T': 640, 'Tp': 128}
    assert physics.traffic_terms('R', visits, False)['sizes'] is None
    writes = [{'S': [0] * 6 + [8, 5, 100], 'T': [0] * 6 + [4, 4, 200]}] * 6
    assert physics.traffic_terms('W', writes, True)['sizes'] == {'S': 416, 'T': 256}


def sample(cycles=300000, duration=200000, duty=.5, waves=152):
    offsets = [10000 + index for index in range(8)]
    vector = [cycles + value for value in offsets] + [cycles] * 8 + [waves] * 8 + [int(304 * cycles * duty), duration]
    return physics.clock_sample(vector, (304, 256), dict(supported=True, offsets=offsets))


def test_clock_domain_and_busy_service():
    values = physics.clock_values(sample())
    assert values['ghz'] == 1.5 and values['duty'] == .5 and values['raw'] > 1.5
    assert not physics.valid_count(sample(waves=304))
    too_short = sample(200000, 100000)
    assert too_short[-1] == ['duration'] and physics.valid_count(too_short)
    with pytest.raises(ValueError, match='unsupported clock'):
        physics.clock_values(too_short)


def test_main_and_post_are_not_one_clock():
    visit = {'S': sample(), 'T': sample(320000, 160000, .75), 'Tp': sample(40000, 30000)}
    terms = physics.decompose(visit)
    assert terms['post'] > 0 and terms['work'] > 0 and terms['clock'] < 0 and terms['duty'] < 0
    assert terms['full'] == pytest.approx(math.log(.95))
    assert terms['full'] == pytest.approx(sum(terms[key] for key in ('work', 'clock', 'duty', 'post')))
    reverse = physics.decompose({'T': visit['S'], 'S': visit['T'], 'Sp': visit['Tp']})
    assert reverse == pytest.approx({key: -value for key, value in terms.items()})
    report = physics.clock_terms([visit] * 6)
    assert report['paired'] == report['both'] == 6 and report['Tp']['n'] == 0
    with pytest.raises(ValueError, match='unsupported counter'):
        physics.decompose(dict(visit, Tp=sample(waves=151)))


def test_support_requires_shared_blocks():
    pair = {'S': sample(), 'T': sample()}
    short = sample(100000, 50000)
    visits = [pair] * 2 + [dict(pair, S=short)] * 2 + [dict(pair, T=short)] * 2
    report = physics.clock_terms(visits)
    assert report['S']['n'] == report['T']['n'] == 4
    assert report['valid'] == 6 and report['paired'] == 2 and 'pair' not in report and 'split' not in report
    assert report['bill']['full'] == 0
    assert 'split' in physics.clock_terms([pair] * 4 + visits[-2:])
