"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_shadow_trace.py"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from eval11 import shadow_audit, shadow_raw, shadow_release, shadow_trace
from graph_origami.evidence import sha


def stamp(seconds):
    return (datetime(2026, 12, 18, tzinfo=timezone.utc) + timedelta(seconds=seconds)).isoformat()


def test_archived_w_scorer_rejects_amended_public_results(monkeypatch):
    original = Path.read_bytes

    def changed(file):
        return original(file) + (b' ' if file == shadow_audit.REPORT else b'')

    monkeypatch.setattr(Path, 'read_bytes', changed)
    with pytest.raises(ValueError, match='w-score.json differs from ' + shadow_audit.DISCLOSURE):
        shadow_audit.archived_score()


def test_b30_is_not_a_timed_or_general_commit_exception():
    for tag, job, kind in [('wh-gate-01', '68905874', 'gate'), ('wh-gate-04', '68905788', 'gate'),
                           ('wh-first-01', '68905874', 'timed')]:
        prior = dict(commit=shadow_raw.B30, prediction=f'polymorphic-tensile/graph/burst11/wh-{kind}.json', sha256='seal')
        with pytest.raises(ValueError, match='unregistered'):
            shadow_raw.submission(dict(prior=prior, tag=tag, job=job), kind, shadow_raw.B29, 'seal', {}, {})


def test_w_no_release_from_a_prefix_or_timed_gate():
    rows = [dict(id=index, phase='gate', gates=dict.fromkeys('abcd'), packets=dict.fromkeys('NBGHJ'),
                 event_us=[], enqueue_us=[], header='header') for index in range(96)]
    frame = dict(replicate=list(range(96)), venue=dict(binding_sha256='device'))
    gate = dict(kind='gate', records={'gate': rows}, chunks=list(range(4)), binding_sha256='device',
                publication=dict(revision=shadow_raw.B29))
    assert len(shadow_release.admission(frame, gate)) == 64
    rows[-1]['event_us'].append(1.)
    with pytest.raises(ValueError, match='incomplete'):
        shadow_release.admission(frame, gate)
    rows.pop()
    with pytest.raises(ValueError, match='incomplete'):
        shadow_release.admission(frame, gate)


def test_w_deadline_is_inclusive_and_both_passes_ordered():
    schedule = list(shadow_raw.schedule('timed', list(range(96))))
    publication = dict(committed=stamp(0), pushed=stamp(1), verified_at=stamp(26))
    chunks = [dict(job=index, tag=tag, start=stamp(3 * index + 1), end=stamp(3 * index + 3))
              for index, (tag, _, _) in enumerate(schedule)]
    result = shadow_trace.windows(chunks, schedule, publication, stamp(24))
    assert result['span_s'] == 23 and result['suite_s'] == 16 and result['idle_pct'] is None
    for invalid in (chunks[:-1], chunks[:4] * 2, list(reversed(chunks))):
        with pytest.raises(ValueError):
            shadow_trace.windows(invalid, schedule, publication, stamp(24))
    with pytest.raises(ValueError, match='late'):
        shadow_trace.windows(chunks, schedule, publication, stamp(23.999))


def test_w_missing_slot_and_interleaved_processes_refuse_the_batch():
    rows = [dict(id=index, phase='repeat', tag='batch', start=stamp(index), end=stamp(index + 1),
                 event_us=[1] * 144, enqueue_us=[2] * 144) for index in range(24)]
    cases = [dict(id=row['id']) for row in rows]
    shadow_trace.order(rows, cases, 'batch', stamp(0), stamp(24), 'repeat')
    for change in (dict(phase='first'), dict(start=stamp(8.999)), dict(id=8), dict(event_us=[1] * 143)):
        altered = [*rows[:9], dict(rows[9], **change), *rows[10:]]
        with pytest.raises(ValueError, match='process'):
            shadow_trace.order(altered, cases, 'batch', stamp(0), stamp(24), 'repeat')


def test_w_reader_digest_alone_does_not_replace_raw_receipt():
    card = dict(runtime=3, driver=4, reported_product='generic', product='witness')
    binding = dict(max_mhz=2, devices={'0': card})
    wire = SimpleNamespace(replay=lambda *args: None, slots=lambda *args: [(0, 1, 2)])
    raw = b'DEVICE gfx1201 32 3 4 2000 generic\npayload\nSLOT 0 1 2 1 3.000000000 1.000000000\nEND\n\nSTDERR\n'
    gate = dict(header='DEVICE gfx1201 32 3 4 2000 witness\npayload\n', packets={}, gates={}, image='one', uid=5)
    row = dict(gate, event_us=[3.], enqueue_us=[1.], phase='first', stderr='', raw_transcript=sha(raw))
    shadow_trace.process(gate, {}, row, gate, binding, wire)
    for change in (dict(header=gate['header'] + 'x'), dict(uid=7), dict(raw_transcript='other'), dict(event_us=[4.])):
        with pytest.raises(ValueError):
            shadow_trace.process(gate, {}, dict(row, **change), gate, binding, wire)


def test_w_transport_commits_phase_order_body_and_original_device_bytes():
    examples = [dict(id='a', raw_transcript='raw1', transcript='reader'),
                dict(id='b', raw_transcript='raw2', transcript='reader')]
    records = dict(first=examples, repeat=list(reversed(examples)))
    digest = shadow_trace.transport(records)
    assert shadow_trace.transport(dict(reversed(list(records.items())))) == digest
    assert shadow_trace.transport(dict(records, first=records['repeat'])) != digest
    for change in (dict(raw_transcript='reader'), dict(id='b')):
        altered = [dict(examples[0], **change), examples[1]]
        assert shadow_trace.transport(dict(records, first=altered)) != digest
