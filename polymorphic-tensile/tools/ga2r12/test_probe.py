"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/ga2r12/test_probe.py."""

from datetime import datetime, timedelta

import pytest

from ga2r12 import capture, control, post_result, probe
from graph_origami.evidence import parse, sha, verified
from perfwave9.panel import compact


def test_shape_draw_uses_no_labels():
    rows = list(map(parse, verified(probe.SOURCE, probe.H0).splitlines()))
    keys = ('elements', 'site', 'allocation', 'vector', 'workspace', 'out', 'mnk', 'groups', 'native_post')
    stripped = [{key: row[key] for key in keys} for row in reversed(rows)]
    for row in stripped:
        row['mnk'] = row['mnk'][:2]
    shapes = probe.select(stripped)
    assert shapes == probe.select(rows)
    assert len(control.schedule(shapes).splitlines()) == len(shapes) == 21
    assert sum(item['R17_us'] is None for item in shapes) == 12
    assert all(item['groups'][1] == -(-item['M'] * item['N'] // 1024) for item in shapes)


def fixture(counters=True):
    shape = dict(id=0, out='f32', groups=[6, 3], M=32, N=96, workspace=24576)
    visits = 2 if counters else 8
    rows = []
    for index in range(2 * visits):
        groups = shape['groups'][index % 2]
        rows.append(dict(id=index + 1, agent='4', queue=3, kernel=22 + index % 2, groups=groups,
                         width=256, start=4000 * index + 1000, end=4000 * index + 3000, counts=[4 * groups]))
    return [f'PAIR 0 {visits}'], [shape], rows


def test_trace_and_counters_have_independent_ids():
    pmc, _ = capture.dispatches(*fixture(), counters=True)
    lines, shapes, rows = fixture(False)
    for row in rows:
        row['kernel'] += 100
    trace, times = capture.dispatches(lines, shapes, rows, counters=False)
    assert trace['mapped']['f32'] != pmc['mapped']['f32']
    assert pmc['waves'] == 72 and trace['dispatches'] == 16
    assert times == [dict(gap_us=2., post_us=2., combined_us=4.)]


@pytest.mark.parametrize('key,value', [('counts', [23]), ('width', 128), ('groups', 3), ('queue', 1),
                                       ('agent', '3'), ('id', 2), ('end', 5001), ('kernel', 99)])
def test_reject_corrupt_first_dispatch_even_on_warmup(key, value):
    lines, shapes, rows = fixture()
    rows[0][key] = value
    with pytest.raises(ValueError):
        capture.dispatches(lines, shapes, rows, counters=True)


def test_reject_alias_and_truncation():
    lines, shapes, rows = fixture()
    for row in rows:
        row['kernel'] = 9
    with pytest.raises(ValueError, match='aliased'):
        capture.dispatches(lines, shapes, rows, counters=True)
    with pytest.raises(ValueError, match='incomplete'):
        capture.dispatches(lines, shapes, rows[:-1], counters=True)


def test_events_are_paired_and_requires_both_gates():
    _, shapes, _ = fixture()
    lines = ['EXACT 0 0 9216 512']
    for block in range(12):
        for slot, mode in enumerate('PWWP' if block % 2 else 'WPPW'):
            lines.append(f'EVENT {block} 0 {slot} {mode} {1 + slot + 2 * (mode == "P")}')
    lines.append('EXACT 1 0 9216 512')
    assert capture.events(lines, shapes) == [[2.] * 12]
    for invalid in (lines[:-1], lines[1:], lines + ['extra'], lines[:15] + lines[16:]):
        with pytest.raises(ValueError):
            capture.events(invalid, shapes)


def test_transfer_cannot_pass_on_pooled_only():
    shapes = probe.select(map(parse, verified(probe.SOURCE, probe.H0).splitlines()))
    samples = [[shape['R17_us'] or shape['native_us']] * 12 for shape in shapes]
    empty_trace = [{}] * len(samples)
    assert capture.compare(shapes, samples, empty_trace)['transfer']
    for shape in shapes:
        if shape['out'] == 'f32':
            samples[shape['id']] = [shape['native_us']] * 12
    decision = capture.compare(shapes, samples, empty_trace)
    assert decision['groups']['matched']['minus_native'] < 0
    assert not decision['transfer']


def test_publication_requires_unadjusted_margin():
    witness = parse(verified(capture.OUT / 'h1-publication.json', 'HEAD'))
    pushed = datetime.fromisoformat(witness['pushed'])
    witness['verified_at'] = (pushed + timedelta(seconds=1)).isoformat()
    start = dict(commit=witness['revision'], started=(pushed + timedelta(seconds=60)).isoformat())
    assert post_result.margin(witness, start) == 60
    with pytest.raises(ValueError):
        post_result.margin(witness, dict(start, started=(pushed + timedelta(seconds=59.99)).isoformat()))
    with pytest.raises(ValueError):
        post_result.margin(witness, dict(start, commit='changed'))


def test_receipts_reject_partial_or_mixed_chunk():
    seal = verified(control.FREEZE, 'HEAD')
    stamp = '2026-12-18T10:20:00-08:00'
    sample = dict(kind='pool-sample', time=stamp, tranche=control.LABEL, idle_gpus=list(range(8)))
    meta = dict(skus=['M3000100'] * 8, power_cap_w=[750] * 8, clocks='fixture')
    start = dict(sample, kind='timed-start', commit='pin', started=stamp, gpu='2', sha256=sha(seal), meta=meta)
    receipt = dict(sample, kind='ga2r12-capture', commit='pin', gpu='2', hashes=dict.fromkeys(capture.FILES, 'hash'),
                   schedule_sha256=parse(seal)['capture']['schedule_sha256'], after=meta)
    end = dict(start, kind='timed-exit', returncode=0, time='2026-12-18T10:20:01-08:00')

    def check(records):
        return capture.receipts(b''.join(map(compact, records)), 'pin', seal)

    records = [sample, start, receipt, end, dict(sample, time=end['time'])]
    assert check(records)[1]['seconds'] == 1
    for bad in (dict(receipt, gpu='3'), dict(receipt, hashes={}), dict(receipt, commit='new'),
                dict(receipt, after=dict(meta, power_cap_w=[700] * 8))):
        with pytest.raises(ValueError):
            check([*records[:2], bad, *records[3:]])
    with pytest.raises(ValueError):
        check(records[:-1])
