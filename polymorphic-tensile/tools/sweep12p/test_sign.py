"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/sweep12p/test_sign.py."""

import pytest

from eval12 import pool, score, sg2
from sweep12p import sign


def test_sg2_route():
    assert pool.path('SG2', 'plan.json').parent.name == 'codex-sweep12p'
    assert sg2.OUT.parent.name == 'eval12' and sg2.OUT.name == 'sg2-reserve.json'
    assert pool.branch('SG2') == 'origin/pt/codex-sweep12p'
    assert pool.branch('SG') == 'origin/pt/codex-eval12'


def test_pair():
    labels = [dict(observed=-1 if index < 52 else 1, resolved=index < 60 or index >= 100,
                   repeat=None, natural=2, logic_file='exposed', between_pp=.1,
                   predicted_pct={'P1': -1 if index < 52 else 1, 'P1+S': -1 if index < 100 else 1, 'zero': 0, 'F0': 1})
              for index in range(1000)]
    report = score.sign_panel(labels, sign.SEED)
    assert report['primary']['passed'] and report['primary']['calls']['net'] == 44
    assert report['paired']['net_hits'] == -8 and report['paired']['difference'] == -.008
    assert report['secondary']['contrast'] == 'P1+S minus P1'
    labels[0]['resolved'] = None
    with pytest.raises(ValueError):
        score.sign_panel(labels, sign.SEED)


def test_abstention():
    row = dict(uid='id', body='body', problem='problem', ga=3, natural=2, parts=1)
    job = dict(packets_sha256='digest')
    item = dict(row, **job, abstain='fallback', delta_pct={'P1': 0, 'P1+S': 0, 'zero': 0},
                cycles={arm: {'P1': 1, 'P1+S': 1} for arm in 'ST'})
    assert sign.project(row, item, job) == item['delta_pct']
    item['cycles']['S']['P1+S'] = 2
    item['delta_pct']['P1+S'] = -50
    with pytest.raises(ValueError):
        sign.project(row, item, job)
