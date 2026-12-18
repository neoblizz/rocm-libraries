"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/ga3_10/test_clock.py."""

from collections import Counter

import pytest

from ga3_10 import clock_plan, clock_read, clock_score
from ga3_10.clock_run import FROZEN, JOBS, METRICS
from graph_origami.evidence import parse, verified


def test_clock_forecast_matches_frozen_g_and_all_strata():
    jobs, predictions = clock_plan.population()
    assert parse(verified(JOBS, clock_read.PIN)) == jobs
    record = parse(verified(FROZEN, clock_read.PIN))
    assert predictions == record['predicted_delta']
    assert len(predictions) == 162 and len(record['strata']) == 18
    assert len(METRICS) == 25
    assert all(arm['Fp'] == arm['F0'] for pair in predictions.values() if pair['dtype'] == 'f32'
               for arm in pair['arms'].values())


def test_control_exception_kept_in_seven_stamp_medians_not_rescaled():
    meta, *rows = map(parse, clock_score.ARCHIVE.read_bytes().splitlines())
    control = meta['controls']['1']
    calibration = clock_read.instrument(control['records'])
    assert calibration['supported'] and calibration['validation'][0]['n'] == 7
    doubled = control['records'][67]
    exception, = calibration['exceptions']
    assert exception['position'] == 67 and sum(exception['expected']) == 304
    assert exception['observed'] == doubled['waves'] and sum(doubled['waves']) == 608
    assert doubled['direct_ghz'] > 1e10
    assert [int(value) * 8 for value in doubled['stamp'].split()[1::3]] == doubled['waves']
    assert sum(row['gpu'] == 1 for row in rows) == 20
    assert all('instrument' not in visit['refusals'] for row in rows if row['gpu'] == 1 for visit in row['visits'])
    for item in control['records']:
        if item['groups'] == 76 and item['loops'] == 1024:
            item['cu'] = [1]
    assert not clock_read.instrument(control['records'])['supported']


def test_strict_counter_replay_and_unpaired_block_rejection():
    raw = clock_score.ARCHIVE.read_bytes()
    jobs = parse(verified(JOBS, clock_read.PIN))
    result = clock_score.score(raw, jobs)
    assert result['paired_blocks'] == Counter({'6': 103, '5': 14, '4': 4, '3': 2, '1': 2, '0': 37})
    assert result['tests']['overall']['endpoints'] == 242 and result['tests']['all_six']['bodies'] == 103
    assert result['tests']['exclude_gpu1']['bodies'] == 106 and result['dispatch_refusals']['waves'] == 18
    assert result['tests']['exclude_gpu1']['primary']['difference'] == pytest.approx(-.24835468)
    meta, row = map(parse, raw.splitlines()[:2])
    row['visits'][0]['arm'] = 'T'
    forecast = parse(FROZEN.read_bytes())['predicted_delta'][row['case']]
    with pytest.raises(ValueError, match='unbalanced'):
        clock_score.paired(row, meta['controls'][str(row['gpu'])], forecast)
