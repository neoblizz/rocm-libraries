"""Usage: masked PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_stream.py"""

from collections import Counter

import pytest

from eval11 import blind, stream_plan
from graph_origami.evidence import parse, sha, verified
from perfwave9 import trace, worker
from perfwave9.panel import compact, uid_number


def registered(name):
    return parse(verified(blind.path('L15', name + '.json'), blind.STREAM_PIN))


def test_k6_draw_is_price_free_and_short_draw_refuses():
    rows = registered('plan')['rows']
    assert stream_plan.draw(list(reversed(rows))) == rows
    assert sha(compact([row['id'] for row in rows])) == stream_plan.R91
    with pytest.raises(ValueError, match='short'):
        stream_plan.draw([*rows[:-1], rows[0]])


def test_k6_indirect_alias_through_unselected_entry_refuses():
    rows = registered('plan')['rows'][:2]
    entries = [stream_plan.keys(row)[:4] for row in rows]
    assert stream_plan.components(rows, entries) == 2
    bridge = ('other', rows[1]['symbol'], 'third', rows[0]['body'])
    with pytest.raises(ValueError, match='indirect'):
        stream_plan.components(rows, [*entries, bridge])


def test_l15_jobs_are_st_only_with_both_axes_and_no_gsu_override():
    config, arms = registered('jobs'), registered('packets')
    assert sha(compact(config)) == blind.STREAM_JOBS
    assert blind.binary('L15').parts[-2:] == ('codex-sk11', 'probe')
    assert Counter(item['kind'] for item in config['jobs'].values()) == {'tree': 88, 'parallel': 168}
    for case, job in config['jobs'].items():
        assert sha(compact(arms[case])) == job['packets_sha256']
        key, endpoints, pairs = trace.decode(job['command'])
        assert key == case and endpoints.keys() == {'S', 'T'} and pairs == ['ST']
        for arm, (identity, space, launches, mask) in endpoints.items():
            packet = arms[case][arm]
            assert packet['gsu'] == 0 and mask == 3 and int(space) == packet['workspace']
            assert identity == f"{arm} {packet['pick']} {uid_number(job['uid'])} {job['symbol']}"
            assert len(launches) == 1 + (arm == 'S' and job['kind'] == 'parallel')
            assert [text.split()[4] for text in launches] == [item['sha'] for item in packet['launches']]
    for devices in (blind.GPUS, list(range(8))):
        assert all(worker.partition(config['jobs'], devices).values())


def test_l15_requires_complete_admission_and_exact_not_random_cross_arm_bits():
    jobs = registered('jobs')['jobs']
    arms = {'S': [[8, 11]] * 4, 'T': [[8, 11]] + [[8, 12]] * 3}
    rows = {case: dict(gates=arms, failed=[], pairs={}) for case in jobs}
    record = dict(run=dict(codes=[0, 0], jobs_sha256=blind.STREAM_JOBS), rows=rows, replicates={},
                  device='DEVICE gfx942 304 fixture')
    blind.stream_gate(record, jobs)
    arms['T'][0] = [8, 12]
    with pytest.raises(ValueError, match='output'):
        blind.stream_gate(record, jobs)
    arms['T'][0] = [8, 11]
    arms['S'][1] = [10, 11]
    with pytest.raises(ValueError, match='output'):
        blind.stream_gate(record, jobs)
    rows.popitem()
    with pytest.raises(ValueError, match='incomplete'):
        blind.stream_gate(record, jobs)
