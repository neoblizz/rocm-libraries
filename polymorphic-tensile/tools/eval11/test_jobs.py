"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_jobs.py"""

from collections import Counter

import pytest

from eval11 import jobs, registry
from graph_origami.evidence import parse, verified


def test_a_registration_and_strict_launches():
    pin = 'cd3f096fb2b'
    frame, digest = registry.plan('A', pin)
    assert digest == 'f702986ac7c1205d57e185281543be81524d7882e963f7a2cf0476b982a9d5c3'
    rows = frame['rows']
    assert Counter(row['noise_cell'] for row in rows) == {'GA2/single': 7, 'GA3/single': 287, 'GA3/batch': 16}
    assert len(frame['replicate']) == 33 and all(row['natural'] == 1 and row['parts'] == 2 for row in rows)
    text = verified(registry.path('A', 'packets.tsv'), pin).decode()
    tasks, reasons = jobs.bind(frame, text)
    assert len(tasks) == 310 and list(reasons.values()) == ['outside_profile']
    assert tasks == parse(registry.path('A', 'jobs.json').read_bytes())['jobs']


def test_stratum_or_helper_geometry_drift_is_fatal():
    frame, digest = registry.plan('A', 'cd3f096fb2b')
    text = registry.path('A', 'packets.tsv').read_text()
    helper = next(line for line in text.splitlines() if line.split()[4] == '1')
    fields = helper.split()
    fields[6] = str(int(fields[6]) + 1)
    with pytest.raises(ValueError, match='PostGSU'):
        jobs.bind(frame, text.replace(helper, ' '.join(fields)))
    frame['rows'][0]['workspace_bytes'] += 4
    with pytest.raises(ValueError, match='workspace stratum'):
        jobs.bind(frame, text)
