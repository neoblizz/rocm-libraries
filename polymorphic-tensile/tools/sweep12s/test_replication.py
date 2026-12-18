"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/sweep12s."""

from datetime import timedelta

import pytest

from sweep12s import replication


def test_last_push_not_commit_or_fetch(monkeypatch):
    history = '''later ref@{2026-12-18T15:00:01-08:00} update by push
fetched ref@{2026-12-18T15:00:00-08:00} fetch
seal ref@{2026-12-18T15:00:00-08:00} update by push'''
    monkeypatch.setattr(replication, 'git', lambda *args: history)
    assert replication.published_at(replication.CUT) == ('seal', replication.CUT.isoformat())
    with pytest.raises(ValueError, match='no confirmed publication'):
        replication.published_at(replication.CUT - timedelta(seconds=1))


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
