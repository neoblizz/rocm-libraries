#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand:$BUILD/py python3 -B -m kstart.score FREEZE RAW [--write]."""

from math import expm1
import sys

from graph_origami.evidence import encode, git, parse, publish, require, sha, verified
from kstart.contrast import BLOCKS, contrast
from kstart.dispatch import checked
from kstart.forecast import build, routed_edit
from kstart.identify import describe
from kstart.register import EDITS
from kstart.registry import STORE
from kstart.statistics_panel import score


def observation(item, gate, sample):
    row = dict(item['key'], axis=item['axis'], starts=item['starts'], refusal=item['refusal'],
               validation=item.get('validation'))
    if item['refusal'] is not None:
        require(sample is None, 'timed a refusal')
        return row
    require(gate['refusal'] is None and sample is not None and item['identity'] == gate['identity'],
            'missing gate or attempt')
    row.update(prices=item['delta_pct'], spread=item['endpoints']['spread']['spread'])
    if sample['refusal'] is not None:
        row.update(refusal=sample['refusal'])
        return row
    axis = item['axis']
    require(encode(dict(sample, blocks={}, host=[])) == encode(gate) and list(sample['blocks']) == [axis]
            and len(sample['host']) == 8 * BLOCKS, 'not the validated gate or schedule')
    result = describe(contrast(sample['blocks'][axis], row['prices']['ext']))
    row.update(result, host_at_least_event=sum(value >= 1 for value in sample['host']),
               delta_pct=100 * expm1(result['active']['log']), sham_pct=100 * expm1(result['sham']['log']))
    return row


def bitwise_counts(rows):
    counts = {}
    for name in ('all', 'M', 'N'):
        selected = [row for row in rows if name in ('all', row['axis'])]
        tested = [row['validation'] for row in selected if row['validation'] is not None]
        counts[name] = dict(planned=len(selected), tested=len(tested),
                            on_clean=sum(not any(item['on'].values()) for item in tested),
                            control_clean=sum(not any(item['control'].values()) for item in tested),
                            off_rows=sum(item['off']['rows'] > 0 for item in tested),
                            off_cols=sum(item['off']['cols'] > 0 for item in tested),
                            off_any=sum(any(item['off'].values()) for item in tested),
                            general_changed=sum(item['general_changed'] for item in tested))
    return counts


def evaluate(freeze_pin, raw_pin):
    raw = verified(STORE / 'forecast.json', freeze_pin)
    freeze = parse(raw)
    git('merge-base', '--is-ancestor', freeze['gate'], freeze_pin)
    for name, digest in freeze['sources'].items():
        require(sha(verified(name, freeze_pin)) == digest, 'forecast source mismatch')
    regenerated, edit, gates = build(freeze['panel'], freeze['gate'])
    require(encode(regenerated) == raw and encode(edit) == verified(EDITS / 'codex-kstart-freeze.json', freeze_pin),
            'different prediction')
    timed = checked('measure', freeze_pin, raw_pin)
    rows = []
    for item in freeze['rows']:
        key = item['key']['id']
        rows.append(observation(item, gates[key], timed.pop(key, None)))
    require(not timed, 'extra timing')
    results, decision = score(rows)
    require(not decision['supported'], 'a null rate cannot support an incremental win')
    evidence = dict(panel=freeze['panel'], gates=freeze['gate'], freeze=freeze_pin, forecast_sha256=sha(raw),
                    raw=raw_pin, raw_sha256=sha(verified(STORE / 'measure-raw.json', raw_pin)))
    result = dict(schema='codex-kstart/scores/1', evidence=evidence, method=freeze['method'], rows=rows,
                  results=results, decision=decision, bitwise=bitwise_counts(rows))
    pairs = []
    for row in rows:
        pair = dict(id=row['id'], uid=row['uid'], axis=row['axis'], refusal=row['refusal'])
        if row['refusal'] is None:
            pair.update(delta_pct=row['delta_pct'], sham_pct=row['sham_pct'], spread=row['spread'],
                        log_change=row['active']['log'], floor_log=row['active']['floor'])
        pairs.append(pair)
    measured = dict(pairs=pairs, verdict=decision, bitwise=result['bitwise'],
                    signed_log_rate=freeze['rates'], incremental_price=0.,
                    interpretation='signed cost unidentified; no deployed edge or demonstrated recovery')
    record = routed_edit('measured', dict(evidence, detail='graph/origami/kstart/scores.json',
                                          detail_sha256=sha(encode(result))), edit['predicted_delta'], measured)
    return result, record


if __name__ == '__main__':
    require(len(sys.argv) in (3, 4) and sys.argv[3:] in ([], ['--write']), __doc__)
    result, record = evaluate(*sys.argv[1:3])
    for path, payload in [(STORE / 'scores.json', result), (EDITS / 'codex-kstart-measured.json', record)]:
        publish(path, encode(payload), bool(sys.argv[3:]))
    print(result['bitwise'])
    print(result['decision'])
