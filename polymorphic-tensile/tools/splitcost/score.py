#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitcost.score TEST_ARCHIVE_PIN [--write]."""

import argparse
from collections import Counter

import numpy as np

from graph_origami.evidence import encode, git, parse, publish, require, sha, verified
from splitcost.audit import audit
from splitcost.forecast import projection, verify_gates
from splitcost.inventory import BASE, EDITS, LOCAL, PRIMARY
from splitcost.prepare import published
from splitcost.protocol import FIT, OUT, PLAN, RATES, permit_path, read, stage_frame
from splitcost.register import STRATA, graph
from splitcost.statistics import SAMPLES, SEED, contrasts, pair, score
from splitcost.trace import ORDER
from splitcost.validate import forecast_set


FREEZE = 'b34ec47cc06df57bcfaf2dd76e9a6d07fd76a592'
FROZEN_SHA = '46235eeeb8f917a582b78918ec0b6572104c0cc25e252bb0cf2130dcb9c95248'
PERMITS = '8134bd85bca2a63136179d46ccb8aa09be794ede'


def prior(frame, pin):
    frozen = verified(OUT / 'test-freeze.json', FREEZE)
    require(sha(frozen) == FROZEN_SHA, 'not the C14 predictions')
    freeze = parse(frozen)
    published(FREEZE, freeze['model_pin'])
    gate = verify_gates('test', freeze['gate_pin'])
    forecast_set(frame, 'test', gate, freeze)
    require(frame['seed'] == SEED and frame['resamples'] == SAMPLES and freeze['constants_pin'] == FIT
            and sha(verified(OUT / 'constants.json', FIT)) == RATES, 'wrong registration')
    for name, digest in freeze['sources'].items():
        require(sha(verified('tools/splitcost/' + name, freeze['model_pin'])) == digest, 'forecast source drift')
    for name, digest in freeze['inputs'].items():
        require(sha(verified(name, BASE)) == digest, 'graph or backend drift')
    original = projection('test', frame['rows'], freeze)
    require(verified(EDITS / 'codex-splitcost-test-freeze.json', FREEZE) == encode(original), 'graph drift')
    numerical = parse(verified(OUT / 'test-numerical.json', pin))
    require(numerical['pin'] == FREEZE and numerical['freeze_sha256'] == FROZEN_SHA
            and numerical['forecast_records_sha256'] == sha(encode(freeze['forecasts']))
            and numerical['graph_sha256'] == sha(encode(original)) and numerical['estimates'] == len(freeze['forecasts'])
            and numerical['refusals'] == len(freeze['refused']), 'missing numerical replay')
    return freeze, gate, original


def host_pacing(arch, probes):
    ratios = []
    for case, record in probes['passed'].items():
        if case.startswith(arch + '-'):
            events = [record['blocks'][block][role][slot // 3] for block, order in enumerate(ORDER)
                      for slot, role in enumerate(order + order[::-1])]
            ratios.extend(host / event for host, event in zip(record['host_slots'], events, strict=True))
    require(ratios and np.isfinite(ratios).all(), 'invalid host/event ratios')
    median, p99, maximum = np.percentile(ratios, [50, 99, 100]).tolist()
    return dict(slots=len(ratios), median=median, p99=p99, maximum=maximum,
                at_least_0_9=sum(value >= .9 for value in ratios))


def join(frame, gate, freeze, receipts):
    forecast_set(frame, 'test', gate, freeze)
    labels, timing_refusals = receipts['passed'], receipts['refused']
    require(receipts['stage'] == receipts['role'] == 'test' and receipts['plan_sha256'] == PLAN
            and labels.keys().isdisjoint(timing_refusals)
            and labels.keys() | timing_refusals.keys() == freeze['forecasts'].keys()
            and all(reason == 'post-dispatch-interference' for reason in timing_refusals.values()),
            'missing or duplicate timed decision')
    rows = []
    for item in frame['rows']:
        case = item['id']
        capture = gate['passed'].get(case)
        estimate = freeze['forecasts'].get(case)
        result = {key: item[key] for key in ('id', 'arch', 'uid', 'index', 'body', 'symbol', 'lane', 'source',
                                              'problem', 'stratum', 'exact', 'parts', 'tiles', 'slots')}
        result.update(freeze['support'][case])
        result.update(gate_sha256=capture['attempt_sha256'] if capture else None,
                      prices=estimate['delta_pct'] if estimate else None)
        if case not in labels:
            stage = 'gate' if not capture else 'forecast' if not estimate else 'timing'
            result.update(refused_at=stage, reason=freeze['refused'].get(case) or timing_refusals[case])
        else:
            result.update(pair(labels[case]), attempt_sha256=labels[case]['attempt_sha256'])
        rows.append(result)
    require(len(rows) == len({row['id'] for row in rows}) == len(freeze['refused']) + len(labels) + len(timing_refusals)
            and len(labels) == len({row['attempt_sha256'] for row in rows if 'observed' in row}), 'reused observation')
    return rows


def summarize(rows):
    complete = [row for row in rows if 'observed' in row]
    counts = dict(assigned=len(rows), complete=len(complete), assigned_uids=len({row['uid'] for row in rows}),
                  refused=dict(Counter(row['refused_at'] for row in rows if 'refused_at' in row)))
    if not complete:
        return counts
    units = {unit: score(complete, unit) for unit in ('uid', 'problem')}
    return counts | units


def architecture(arch, rows, probes, lane):
    panel = [row for row in rows if row['arch'] == arch]
    require(panel and all(row['lane'] == lane for row in panel), 'mixed lanes')
    transfer = [row for row in panel if not row['exact']]
    exact = [row for row in panel if row['exact']]
    groups = dict(transfer=summarize(transfer), exact=summarize(exact))
    for stratum in STRATA:
        groups[stratum] = summarize([row for row in transfer if row['stratum'] == stratum])
    for flag, name in [(False, 'inside'), (True, 'extrapolated')]:
        groups[name] = summarize([row for row in transfer if row['extrapolated'] == flag])
    for layout in sorted({row['layout'] for row in transfer}):
        groups[layout] = summarize([row for row in transfer if row['layout'] == layout])
    return dict(lane=lane, groups=groups, probe_host_over_event=host_pacing(arch, probes))


def measured_edit(original, scores):
    evidence = original['evidence'] | {'graph/splitcost/scores.json': sha(encode(scores)),
        'graph/splitcost/test-raw.json': scores['test_raw_sha256'], 'graph/splitcost/test.json': scores['test_sha256'],
        'graph/edits/codex-splitcost-test-freeze.json': sha(encode(original))}
    rows = []
    for assigned, row in zip(original['rows'], scores['rows'], strict=True):
        require(row['id'] == assigned['id'] and row['prices'] == assigned['predicted_delta_pct'], 'edit mismatch')
        entry = assigned | dict(symbol=row['symbol'], gate_sha256=row['gate_sha256'])
        if 'observed' in row:
            observed = row['observed']
            cost = row['prices']['ext+cost']
            entry.update(measured_delta_pct=observed, sd_pp=row['sd_pp'], floor_pp=row['floor'],
                         sign_resolved=abs(observed) > row['floor'], size_resolved=abs(observed) > 2 * row['floor'],
                         signed_error_pp=cost - observed, size_error_pp=abs(cost) - abs(observed),
                         attempt_sha256=row['attempt_sha256'])
        else:
            entry.update(refusal=row['reason'], refused_at=row['refused_at'])
        rows.append(entry)
    result = graph('test', evidence, rows)
    hypotheses = scores['hypotheses']
    strata = {}
    for arch, panel in scores['arches'].items():
        strata[arch] = {}
        for name in STRATA:
            group = panel['groups'][name]
            if not group['complete']:
                strata[arch][name] = dict(complete=0)
                continue
            sample = group['problem']
            model = sample['models']['ext+cost']
            strata[arch][name] = dict(complete=group['complete'], observed_pct=sample['observed'],
                                     predicted_pct=model['predicted'], speedups=sample['speedups'],
                                     sign_accuracy=model['sign_accuracy'], loss_vs_zero=model['vs_zero']['loss'])
    result.update(forecast_pin=FREEZE, archive_pin=scores['test_pin'], hypotheses=hypotheses,
                  units='latency percent relative to USO1 GSU1; negative faster; errors prediction minus observed',
                  recovery=dict(trigger='remove USO1 GSU1 state', compensation='add USO1 GSU g MultipleBuffer, same body',
                                enabled_by_default=False, candidate_price='ext+cost' if hypotheses['H1']['passed'] else None,
                                beats_ext=hypotheses['H2']['passed'], direct='ext unchanged', strata=strata,
                                split='ext - native_post + F + R*(4g+2)*M*N + W*(4g-2)*M*N reference cycles',
                                rates='graph/splitcost/constants.json:arches.<arch>.rates',
                                guard='refuse outside admitted byte ranges or registered regime; no substitution',
                                scope='gfx942 transfer BF16 NN/TN warm; gfx1201 TN and exact companions descriptive',
                                costs=dict(packing_bytes=0, extra_launches=1, dense_bytes='4gMN',
                                           reservation='row.padded', logical_partial_bytes='8gMN'),
                                numerics='row/column gates on each arm, not bitwise equality across edits',
                                deployment='not authorized by prediction; check same-body support, correctness and gain'))
    return result


def document(pin, code_pin):
    published(pin, FREEZE)
    published(code_pin, pin)
    frame = stage_frame('test')
    freeze, gate, original = prior(frame, pin)
    checks = {'tools/splitcost/score.py': code_pin, 'tools/splitcost/statistics.py': FREEZE,
              'tools/splitx/score.py': BASE, 'tools/graph_origami/score.py': BASE}
    sources = {name: sha(verified(name, revision)) for name, revision in checks.items()}
    permits = read(OUT / 'test.json')['permit_pin']
    require(permits == PERMITS, 'not the published T8 permits')
    for arch in (LOCAL, PRIMARY):
        permit = read(permit_path('test', arch))
        require(permit['code_pin'] == FREEZE and permit['inputs']['test-freeze.json'] == FROZEN_SHA,
                'approval does not bind C14')
    receipts = audit('test', permits, at=pin)
    rows = join(frame, gate, freeze, receipts)
    constants = read(OUT / 'constants.json')
    probe = parse(verified(OUT / 'probe.json', constants['probe_pin']))
    require(sha(encode(probe)) == constants['probe_sha256'], 'different probe for diagnostics')
    arches = {arch: architecture(arch, rows, probe, freeze['timing_lanes'][arch]) for arch in (PRIMARY, LOCAL)}
    hypotheses = contrasts(arches[PRIMARY]['groups']['transfer'])
    data = dict(schema='splitcost/scores/1', plan_sha256=PLAN, test_pin=pin, code_pin=code_pin, sources=sources,
                freeze=FREEZE, freeze_sha256=FROZEN_SHA, constants_pin=FIT, constants_sha256=RATES,
                test_sha256=sha(encode(receipts)), test_raw_sha256=receipts['attempts_sha256'], permits=permits,
                primary=frame['primary'], secondary=freeze['secondary'], hypotheses=hypotheses, seed=SEED,
                resamples=SAMPLES, intervals='paired UID cluster percentile; conditional metrics on defined draws',
                units='latency percent; negative faster; difference of median absolute log errors; biases forecast minus observed',
                scope='no pooling; all cuts except exact are transfer; ext+round descriptive only', arches=arches, rows=rows)
    return data, measured_edit(original, data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive_pin')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    path = OUT / 'scores.json'
    revision = git('rev-parse', 'HEAD') if args.write else read(path)['code_pin']
    output, edit = document(args.archive_pin, revision)
    publish(path, encode(output), args.write)
    publish(EDITS / 'codex-splitcost-test.json', encode(edit), args.write)
    print(output['hypotheses'])
