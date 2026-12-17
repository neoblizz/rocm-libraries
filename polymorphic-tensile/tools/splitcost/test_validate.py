"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitcost/test_validate.py."""

from copy import deepcopy

import pytest

from splitcost import protocol
from splitcost.protocol import OUT, gates, read, stage_frame
from splitcost.validate import check, forecast_set


@pytest.fixture(scope='module')
def probe():
    frame, gate, freeze = stage_frame('probe'), gates('probe'), read(OUT / 'probe-freeze.json')
    forecast_set(frame, 'probe', gate, freeze)
    return frame, gate, freeze


def test_semantics(probe):
    frame, gate, freeze = probe
    for row in frame['rows']:
        if row['role'] != 'probe':
            continue
        key = row['id']
        admitted, value = gate['passed'][key], freeze['forecasts'][key]
        for field, wrong in [('index', -1), ('uid', ''), ('packets', []), ('capture_sha256', ''),
                             ('component_cycles', {}), ('delta_pct', {}), ('predicted_us', {}),
                             ('delta_cycles', {}), ('symbol', ''), ('body', '')]:
            with pytest.raises((KeyError, ValueError)):
                check(row, frame, admitted, value | {field: wrong})
        with pytest.raises(ValueError):
            check(row, frame, admitted, dict(capture_sha256=value['capture_sha256']))
        for change in (float('nan'), 0, -2, True, float('inf')):
            broken = deepcopy(value)
            broken['after']['cycles']['ext'] = change
            with pytest.raises(ValueError):
                check(row, frame, admitted, broken)


def test_partition(probe):
    frame, gate, freeze = probe
    case = next(iter(freeze['forecasts']))
    for broken in (freeze | dict(forecasts={}), freeze | dict(refused={case: 'extra'}),
                   freeze | dict(refused={'unknown': 'missing'})):
        with pytest.raises(ValueError):
            forecast_set(frame, 'probe', gate, broken)


def test_reduced_forecast_at_ingress(probe, monkeypatch):
    frame, _, freeze = probe
    permit = read(OUT / 'probe-gfx1201-permit.json')
    protocol.validate_permit(permit, 'probe', 'gfx1201')
    first = next(key for key in freeze['forecasts'] if key.startswith('gfx1201-'))
    partial = deepcopy(freeze)
    partial['forecasts'][first] = dict(capture_sha256=freeze['forecasts'][first]['capture_sha256'])
    monkeypatch.setattr(protocol, 'read', lambda path: partial if path.name == 'probe-freeze.json' else read(path))
    with pytest.raises(ValueError, match='identity mismatch'):
        protocol.validate_permit(permit, 'probe', 'gfx1201')
    with pytest.raises(ValueError, match='identity mismatch'):
        list(protocol.selection(frame, 'probe', 'local'))
