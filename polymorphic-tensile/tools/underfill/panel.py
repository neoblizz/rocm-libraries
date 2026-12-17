#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:$BUILD/py python3 -B -m underfill.panel [--write]. Requires a pass and constants grant."""

import argparse
import math

from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified
from splitcost.protocol import approval
from splitx.protocol import approval_time, read
from underfill.audit import decode, introduction
from underfill.cap import LOCAL, curves
from underfill.design import CAP, EDITS, OUT, UNCAPPED, edit, identity, plan
from underfill.observations import F3
from underfill.prepare import published
from underfill.protocol import BOUNDS, PLAN, PRIOR, path, request


def eligible(report):
    require(report['arch'] == LOCAL and report['data'] == 'probe only' and report['stop'] == []
            and report['prior_sha256'] == PRIOR and report['bounds_sha256'] == BOUNDS, 'stopped or foreign fit')
    support = report['support']
    require(support['bodies'] >= 4 and support['shapes'] >= 2 and support['points'] == support['series'] * 6
            and support['bodies'] <= support['series'] <= 12, 'unsupported estimate')
    lower, upper = report['median_inverse_interval']
    share, peak = report['domain']
    service = report['service']
    require(type(service) is float and math.isfinite(service) and 0 < share < service == lower <= upper < peak
            and 0 <= report['held_out_loss'] < report['uncapped_loss'] < math.inf, 'boundary or failed shrinkage')
    return service


def project(frame, document):
    record = edit('local-panel-freeze')
    record.update(regime='gfx1201 BF16 TT USO1, batch=1, F1 transfers; descriptive only',
                  hypothesis='local service-or-clock proxy; no causal L2 claim or graph weight',
                  service=document['service'], constants_pin=document['constants_pin'])
    record['evidence'].update({'graph/underfill/constants.json': document['constants_sha256'],
                               'graph/underfill/panel-freeze.json': sha(encode(document)),
                               'graph/underfill/panel-gate-gfx1201-summary.json': document['gate_sha256']})
    for row in frame['rows']:
        if row['arch'] != LOCAL or row['role'] != 'panel':
            continue
        forecast = document['forecasts'][row['id']]
        require(encode(identity(row)) == encode(identity(forecast)) and forecast['measured_delta_pct'] is None,
                'misbound panel row')
        for name in ('stock', UNCAPPED, CAP):
            change = 100 * (forecast['after']['cycles'][name] / forecast['before']['cycles'][name] - 1)
            require(forecast['predicted_delta_pct'][name] == change and math.isfinite(change) and change > -100,
                    'non-reproducible frozen prediction')
        record['rows'].append(forecast)
    require(len(record['rows']) == len(document['forecasts']) == 18, 'missing local forecast')
    return record


def frozen_panel(frame, pin):
    document = parse(verified(OUT / 'panel-freeze.json', pin))
    constants = verified(OUT / 'constants.json', document['constants_pin'])
    gate = verified(path('panel-gate', LOCAL, 'summary'), pin)
    require(sha(constants) == document['constants_sha256'] and eligible(parse(constants)) == document['service']
            and document['gate_sha256'] == sha(gate) and document['plan_sha256'] == PLAN, 'wrong conditional freeze')
    record = project(frame, document)
    name = 'graph/edits/codex-underfill-local-panel-freeze.json'
    require(verified(name, pin) == encode(record), 'graph vs forecast mismatch')
    record['evidence'][name] = sha(encode(record))
    return record


def freeze(write=False):
    report = read(OUT / 'constants.json')
    service = eligible(report)
    pin, _ = introduction(OUT / 'constants.json', F3)
    decision = (ROOT / 'sessions/codex-underfill/ORCHESTRATOR.md').read_text()
    grant = approval(decision, 'constants', pin)
    require(published(pin) <= approval_time(grant['issued_utc']), 'approval predates fit')
    from underfill.fit import document as replay_fit
    from underfill.freeze import endpoint
    from splitcost.model import cycles_per_us

    require(encode(report) == encode(replay_fit()), 'non-reproducible estimate')
    gate = decode('panel-gate', LOCAL)
    require(len(gate['passed']) == 18 and not gate['refused'], 'local panel gates incomplete')
    frame = plan()
    models = curves(frame, {(LOCAL, 'panel')})
    result = dict(schema='underfill/local-panel/1', plan_sha256=PLAN, gate_sha256=sha(encode(gate)),
                  constants_pin=pin, constants_sha256=sha(encode(report)), grant=grant, service=service, forecasts={})
    for row in frame['rows']:
        if row['arch'] != LOCAL or row['role'] != 'panel':
            continue
        key = row['id']
        prices = []
        for curve in models[key]:
            require((curve.share, curve.peak) == tuple(report['domain']), 'changed cap semantics')
            arm = endpoint(curve, LOCAL)
            arm['cycles'][CAP] = cost = curve.price(service)
            require(0 < curve.fastest <= cost <= curve.fair, 'outside local price bound')
            arm['reference_us'][CAP] = cost / cycles_per_us(LOCAL)
            prices.append(arm)
        before, after = prices
        change = {key: 100 * (after['cycles'][key] / before['cycles'][key] - 1) for key in ('stock', UNCAPPED, CAP)}
        result['forecasts'][key] = identity(row) | dict(reference=key, before=before, after=after,
                                                       predicted_delta_pct=change | dict(zero=0), measured_delta_pct=None)
    record = project(frame, result)
    publish(OUT / 'panel-freeze.json', encode(result), write)
    publish(EDITS / 'codex-underfill-local-panel-freeze.json', encode(record), write)
    publish(path('panel', LOCAL, 'request'), encode(request('panel', LOCAL, gate)), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    freeze(parser.parse_args().write)
