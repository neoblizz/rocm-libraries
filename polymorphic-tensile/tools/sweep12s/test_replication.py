"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/sweep12s."""

from datetime import timedelta

import pytest

from sweep12s import replication


@pytest.mark.parametrize('cut', [replication.CUT, replication.datetime.fromisoformat('2026-12-18T15:00:00-08:00')])
def test_last_push_not_commit_or_fetch(monkeypatch, cut):
    history = (f'later ref@{{{(cut + timedelta(seconds=1)).isoformat()}}} update by push\n'
               f'fetched ref@{{{cut.isoformat()}}} fetch\n'
               f'seal ref@{{{cut.isoformat()}}} update by push')
    monkeypatch.setattr(replication, 'git', lambda *args: history)
    assert replication.published_at(cut) == ('seal', cut.isoformat())
    with pytest.raises(ValueError, match='no confirmed publication'):
        replication.published_at(cut - timedelta(seconds=1))


def test_numeric_order_only_published_labels(monkeypatch):
    def tree(*args):
        assert args[0] == 'ls-tree' and 'pinned' in args
        return 's100-labels.jsonl\ns11-labels.jsonl\ns01-labels.jsonl\ns12-commitment.json'
    monkeypatch.setattr(replication, 'git', tree)
    assert replication.panels('pinned') == ['S01', 'S11', 'S100']


def test_early_and_repeat_refused(monkeypatch, tmp_path):
    monkeypatch.setattr(replication, 'RECEIPT', tmp_path / 'cut')
    monkeypatch.setattr(replication, 'RESULT', tmp_path / 'result')
    for offset in (1, -1):
        monkeypatch.setattr(replication, 'CUT', replication.datetime.now().astimezone() + timedelta(days=offset))
        if offset < 0:
            replication.RESULT.touch()
        with pytest.raises(ValueError, match='cannot pin'):
            replication.pin_cut()
        with pytest.raises(ValueError, match='one decision'):
            replication.decide()
