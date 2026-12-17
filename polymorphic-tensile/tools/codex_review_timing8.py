#!/usr/bin/env python3
"""Usage: tools/codex_review_timing8.py. Independently check D10 prices, packets and approvals from Git."""

from collections import Counter
from datetime import datetime
from math import isfinite
from struct import unpack_from

from codex_review_detaxis8 import BASE
from codex_review_gates8 import (COLUMN, FOLDER, IDENTITY, PANEL_GRANTS, TARGET, blob, captures, commit_time,
                                 encode, git, parse, pin, require, sha)


GATE_RAW = '6eb689764c55be90078dc32c0c59aad556ee264c'
GATE_SCORE = '286ee3b35831520f8c53a3eb02405086af209a63'
FREEZE = 'e0185f5936cde3a022deb5325022e218e4f48326'
REQUEST = 'd0792b6b29d788eb2021e102ae31a662185b14c4'
STEERING = 'aabf60fd0e1eda6386acd646adfde0a9bb72dbf4'
PRE = 'graph/edits/codex-detaxis-forecast.json'
GRANTS = dict(panel=PANEL_GRANTS['column'], freeze='2026-12-17T15:10:10Z', acquisition='2026-12-17T15:10:10Z')
ARMS = ('off', 'uso1', 'e1')
PAIRS = ('e1/off', 'e1/uso1', 'uso1/off')


def verify_price(case, forecast, prior):
    identity, results, _, receipt = prior
    outputs = {arm: {key: dict(differences=count, nonzero=nonzero, digest=digest)
                     for key, (count, nonzero, digest) in tests.items()} for arm, tests in results.items()}
    validation = dict(version=['70226015', '70226015', '2100000'], identity=identity, outputs=outputs, slots=[])
    require(forecast['key'] == {key: case[key] for key in IDENTITY} and case['release'] == 'GridBased'
            and case['layout'] in ('TT', 'NT') and case['cell']['dtype'] == 'f16'
            and forecast['calls'] == case['launch'][10] and forecast['identity'] == identity
            and forecast['gate_sha256'] == receipt and forecast['validation_sha256'] == sha(encode(validation))
            and forecast['refusal'] is None and forecast['endpoints'].keys() == set(ARMS)
            and all(forecast[key] == case[key] for key in ('layout', 'stratum')), 'different gate support')
    for name, packet in zip(ARMS, case['launch'][12:], strict=True):
        item, prediction = forecast['endpoints'][name], case['predictions'][name]
        word, traverse, grid = unpack_from('<III', bytes.fromhex(packet), 4)
        group, domains = traverse >> 22, (traverse >> 16) & 63
        wgm = dict(wgm=traverse & 65535, wgmxcc=domains, wgmxccchunk=group // domains if domains > 1 else 0,
                   wgmxccsplitk=0)
        stagger = dict(staggerU=prediction['effective'], staggerUMapping=word >> 29, staggerUStrideShift=(word >> 24) & 31)
        launch, context = item['launch'], item['stock_context']
        require(word == item['word'] == prediction['word'] and launch['stagger'] == stagger and launch['mapping'] == wgm
                and launch['grid'] == grid == case['grid'] == context['grid'] == item['trace']['grid']
                and launch['parts'] == context['split'] == 1 and not any(launch[key] for key in
                ('dynamic', 'work_stealing', 'warm', 'mall_phase_excess', 'dram_phase_excess', 'reduction'))
                and context['flags'] == (['wgm_differs'] if context['wgm'] != wgm['wgm'] else []), 'launch drift')
        cost = item['cycles']
        require(item['refusal'] is None and cost.keys() == {'stock', 'ext'} and item['scale'] == 1
                and isfinite(cost['stock']) and cost['stock'] == cost['ext'] > 0, 'non-neutral or invalid price')
    expected = {}
    for pair in PAIRS:
        after, before = (forecast['endpoints'][key]['cycles'] for key in pair.split('/'))
        require(after == before, 'not a flat forecast')
        expected[pair] = dict(delta_cycles=dict(stock=0., ext=0.), delta_pct=dict(stock=0., ext=0., zero=0.))
    require(encode(expected) == encode(forecast['contrasts']), 'incorrect delta')


def registration():
    for first, last in zip((COLUMN, GATE_RAW, GATE_SCORE, FREEZE), (GATE_RAW, GATE_SCORE, FREEZE, REQUEST), strict=True):
        git('merge-base', '--is-ancestor', pin(first, TARGET), pin(last, TARGET))
        require(commit_time(first) < commit_time(last), 'publication order')
    grant = blob(pin(STEERING, 'graph-steer-7'), 'notes/claude-steer-7.md').decode().split(' - T8:')[-1]
    require(f'`APPROVED freeze` and `APPROVED acquisition` on `{FREEZE}`, issued\n  {GRANTS["freeze"]}.' in grant
            and commit_time(REQUEST) < datetime.fromisoformat(GRANTS['freeze'].replace('Z', '+00:00')).timestamp()
            <= commit_time(STEERING), 'grant provenance')
    permits = parse(blob(REQUEST, FOLDER + 'control-time.json'))
    require(permits == dict(panel=COLUMN, freeze=FREEZE, acquisition=FREEZE), 'request drift')
    plan, prior, _ = captures('column', GATE_RAW, {'panel': GRANTS['panel']})
    raw = blob(FREEZE, FOLDER + 'freeze.json')
    frozen, edit = parse(raw), parse(blob(FREEZE, PRE))
    require(sha(raw) == '31338cf2ed62da03e1178ae89a894cbce907e9805b32eab1e23f9ab528965606'
            and raw == blob(REQUEST, FOLDER + 'freeze.json') and frozen['plan_sha256'] == sha(encode(plan))
            and frozen['panel'] == COLUMN and frozen['gate_publication'] == GATE_RAW and frozen['gates'] == GATE_SCORE
            and frozen['gate_sha256'] == sha(blob(GATE_SCORE, 'graph/edits/codex-detaxis-column.json'))
            and frozen['native'] == BASE and frozen['pattern_sha256'] == sha(blob(GATE_SCORE, frozen['pattern']))
            and frozen['graph_sha256'] == sha(blob(BASE, 'graph/graph-v2.json'))
            and frozen['implementation_sha256'] == sha(blob(FREEZE, 'tools/detaxis/forecast.py'))
            and all(sha(blob(BASE, path)) == digest for path, digest in frozen['sources'].items())
            and all(git('rev-parse', BASE + ':' + path) == digest for path, digest in frozen['trees'].items()),
            'forecast provenance')
    changes = {pair: Counter() for pair in PAIRS}
    flags = Counter()
    for case, row in zip(plan['rows'], frozen['rows'], strict=True):
        verify_price(case, row, prior[case['id']])
        for arm in row['endpoints'].values():
            flags.update(arm['stock_context']['flags'])
        for pair in PAIRS:
            after, before = (row['endpoints'][name]['trace'] for name in pair.split('/'))
            for field in ('l2_miss_bytes', 'concentration', 'dram_read_bytes'):
                changes[pair][field] += int(after[field] != before[field])
    projection = {row['key']['id']: row['contrasts'] for row in frozen['rows']}
    require(edit['measured_delta'] is None and edit['evidence']['sha256'] == sha(raw) and len(projection) == 16
            and encode(edit['predicted_delta']['comparisons']) == encode(projection), 'projection drift')
    summary = dict(cases=len(projection), changes=changes, flags=flags, prices_sha256=sha(raw),
                   calls_per_slot_sum=sum(row['calls'] for row in frozen['rows']))
    return frozen, prior, summary


if __name__ == '__main__':
    print(encode(registration()[2]).decode(), end='')
