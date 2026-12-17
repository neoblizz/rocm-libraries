"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/split8/test_replay.py (CPU only)."""

from copy import deepcopy
from math import log
from statistics import correlation, median

import numpy as np
import pytest

from graph_origami.evidence import encode, parse, sha
from split8.archive import RAW
from split8.protocol import FREEZE, OUT, plan
from split8.replay import audit, check_prediction
from split8.score import EDIT, SCORES, contrast, document, graph_record, resolution
from split8.trace import verify


@pytest.fixture(scope='module')
def records():
    return list(map(parse, RAW.read_bytes().splitlines()))


@pytest.fixture(scope='module')
def forecast():
    return parse(FREEZE.read_bytes())


def test_score_and_measured_edit_reproduce():
    score = document()
    assert encode(score) == SCORES.read_bytes()
    edit = graph_record(score)
    assert encode(edit) == EDIT.read_bytes()
    assert [row['id'] for row in edit['rows']] == parse((OUT / 'wave2.json').read_bytes())['eligible']
    assert len({row['body'] for row in edit['rows']}) == 57
    for row in edit['rows']:
        unstarted = row['gpu'] in (0, 6)
        assert bool(row['refusal']) == unstarted
        for field in ('raw_line', 'measured_delta_pct', 'floor_pp', 'sd_pp'):
            assert (row[field] is None) == unstarted
        assert row['edit'] == f"add_node(SummationSplit,g={row['parts']},GSUC=1,GA=2)"


def test_independent_slot_and_cycle_reduction(records, forecast):
    """Start with event slots and endpoint cycles, not cached B/A, prices or scores."""
    summary = parse(SCORES.read_bytes())
    rows = {row['id']: row for row in summary['rows']}
    captured = {entry['id']: entry for entry in records if entry['kind'] == 'split8-case'}
    order = parse((OUT / 'wave2.json').read_bytes())['eligible']
    predicted, observed = [], []
    for case in order:
        if case not in captured:
            continue
        slots = [line.split() for line in captured[case]['stdout'] if line.startswith('SLOT ')]
        assert ''.join(slot[3] for slot in slots) == '01101001' * 4
        times = np.array([float(slot[-2]) for slot in slots]).reshape(8, 4)
        times[1::2] = times[1::2, [1, 0, 3, 2]]
        ratios = times[:, 1:3].sum(1) / times[:, [0, 3]].sum(1)
        mirror = [np.median(200 * abs(times[:, left] - times[:, right]) / (times[:, left] + times[:, right]))
                  for left, right in ((0, 3), (1, 2))]
        row = rows[case]
        assert records[row['raw_line'] - 1] == captured[case]
        assert row['ratios'] == pytest.approx(ratios, abs=1.e-12)
        assert row['floor'] == pytest.approx(max(mirror), abs=1.e-12)
        assert row['sd_pp'] == pytest.approx(100 * ratios.std(ddof=1), abs=1.e-12)
        observed.append(median(ratios))
        endpoints = forecast['forecasts'][case]
        predicted.append(endpoints['after']['cycles']['ext'] / endpoints['before']['cycles']['ext'])
        assert row['observed'] == pytest.approx(100 * (observed[-1] - 1), abs=1.e-12)
        assert row['prices']['ext'] == pytest.approx(100 * (predicted[-1] - 1), abs=1.e-12)
        assert predicted[-1] + max(mirror) / 100 < observed[-1]
        assert (predicted[-1] < 1) == (observed[-1] < 1) == (row['natural'] > 1)
    assert len(predicted) == len(observed) == 43
    ext = np.array([abs(log(price / actual)) for price, actual in zip(predicted, observed)])
    zero = np.array([abs(log(actual)) for actual in observed])
    samples = np.random.default_rng(81057).choice(43, (10000, 43), replace=True)
    gaps = np.sort(ext[samples], axis=1)[:, 21] - np.sort(zero[samples], axis=1)[:, 21]
    assert summary['primary']['gap'] == pytest.approx(median(ext) - median(zero), abs=1.e-12)
    assert summary['primary']['ci95'] == pytest.approx(np.percentile(gaps, [2.5, 97.5]), abs=1.e-12)
    assert summary['primary']['beats_zero'] and sum(ext < zero) == 31
    assert len(set(predicted)) == 42 and len(set(observed)) == 43
    ranks = []
    for values in (predicted, observed):
        ordered = sorted(values)
        ranks.append([ordered.index(value) + (ordered.count(value) + 1) / 2 for value in values])
    assert summary['overall']['methods']['ext']['spearman'] == pytest.approx(correlation(*ranks))
    assert summary['overall']['methods']['stock']['spearman'] is None


@pytest.mark.parametrize('damage', ['cap', 'start', 'reorder', 'partial', 'retry', 'extra_work', 'post'])
def test_shard_admission_and_completion_are_mandatory(records, forecast, damage):
    events = deepcopy(records)
    start = next(event for event in events if event['kind'] == 'timed-start')
    cases = [event for event in events if event['kind'] == 'split8-case' and event['gpu'] == 1]
    if damage == 'cap':
        start['meta']['power_cap_w'][0] = 700
    elif damage == 'start':
        start['commit'] = 'unpublished'
    elif damage == 'reorder':
        cases[0]['id'], cases[1]['id'] = cases[1]['id'], cases[0]['id']
    elif damage == 'partial':
        events.remove(cases[-1])
    elif damage == 'retry':
        events.insert(events.index(cases[0]), cases[0])
    elif damage == 'extra_work':
        failure = next(event for event in events if event['kind'] == 'timed-exit' and event['gpu'] == '6')
        events.insert(events.index(failure), dict(cases[0], gpu=6))
    else:
        next(event for event in events if event['kind'] == 'split8-shard')['after_meta']['clocks'] = ''
    pool = parse((OUT / 'pool.json').read_bytes())
    probe = parse((OUT / 'cpu.json').read_bytes())['build']['probe']
    with pytest.raises(ValueError):
        audit(events, pool, forecast['shards'], probe)


@pytest.mark.parametrize('prefix', ['OFF 0', 'PICK 1', 'PACK 1 1', 'GATE exact 0', 'GATE rows 1 1',
                                    'GATE cols 0 1', 'SLOT 7 3', 'END'])
def test_rehashed_corrupt_transcript_fails(records, prefix):
    frame = plan()
    record = deepcopy(next(item for item in records if item['kind'] == 'split8-case'))
    row = next(entry for entry in frame['rows'] if entry['id'] == record['id'])
    lines = record['stdout']
    index = next(index for index, line in enumerate(lines) if line.startswith(prefix))
    lines[index] = lines[index][:-1] + ('1' if lines[index][-1] == '0' else '0')
    if prefix.startswith('SLOT'):
        lines[index] = lines[index].replace(' 48 ', ' 47 ')
    record['stdout_sha256'] = sha(('\n'.join(lines) + '\n').encode())
    with pytest.raises(ValueError):
        verify(frame, row, record)


def test_prices_cannot_be_replaced_after_the_fact(forecast):
    frame = plan()
    row = next(item for item in frame['rows'] if item['id'] in forecast['forecasts'])
    prediction = deepcopy(forecast['forecasts'][row['id']])
    prediction['delta_pct']['ext'] *= .5
    with pytest.raises(ValueError, match='changed cycle delta'):
        check_prediction(frame, row, prediction)


def test_floor_boundaries_abstentions_and_paired_contrast():
    result = resolution(np.array([1., 2., -3.]), np.ones(3), {'test': np.array([1., 0., 3.])})
    assert (result['direction'], result['size']) == (2, 1)
    model = result['methods']['test']
    assert (model['sign_calls'], model['sign_hits'], model['signed_within'], model['size_within']) == (1, 0, 0, 1)
    losses = dict(ext=np.array([1., 5., 8.]), zero=np.array([5., 1., 7.]))
    assert contrast(losses, dict(seed=81057, draws=10000))['gap'] == 0
    assert median(losses['ext'] - losses['zero']) == 1
