#!/usr/bin/env python3
"""Usage: masked python3 -B -m eval12.ga4 [--write]. Invoke the unchanged M8 on the pushed K2 gate."""

import argparse
from math import isfinite
import subprocess

from eval10.timed import REGISTRY, blob
from eval11.release import chronology
from eval12 import forecast, stream
from eval12.history import path
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save


EDIT = 'polymorphic-tensile/graph/edits/codex-model12-ga4.json'
FILES = ['graph/model12/service.json', 'graph/edits/codex-model12-calibration.json']


def provenance(witness):
    pin = stream.PIN
    require(witness['branch'] == forecast.MODEL and witness['revision'] == witness['observed_tip'] == pin,
            'wrong M8 publisher')
    chronology(witness)
    git('merge-base', '--is-ancestor', pin, forecast.MODEL)
    raw = blob(pin, EDIT)
    evidence = parse(raw)['evidence']
    require(sha(raw) == parse(blob(pin, REGISTRY))[EDIT]['sha256'] and len(evidence['builder_sha256']) == 11 and
            evidence['source']['all_sha256'] == stream.stream_plan.BILLS and
            evidence['source']['supply_sha256'] == stream.stream_plan.SUPPLY and
            evidence['rates_sha256'] == sha(blob(pin, ROOT.name + '/' + FILES[0])), 'K4/K6/M8 linkage')
    for name, digest in evidence['builder_sha256'].items():
        require(sha(blob(pin, ROOT.name + '/' + name)) == digest, 'different M8 source')
    return dict(edit=EDIT, sha256=sha(raw), evidence=evidence)


def project(row, item, job, geometry):
    require(all(row[key] == item[key] for key in (*stream.fresh.packets.KEYS, 'row_sha256', 'code_object', 'kind'))
            and job['packets_sha256'] == item['packets_sha256'] and row['command_sha256'] == sha(job['command'].encode())
            and (item['kind'], item['ga'], item['natural'], item['parts']) == ('parallel', 4, row['parts'], 1),
            'different SK3 job')
    shape = item['components']['geometry']
    require(all(shape[key] == geometry[key] for key in ('vw', 'groups', 'grid', 'parts')), 'unbound helper or grid')
    costs = item['cycles']
    require(costs.keys() == {'S', 'T'} and all(set(arm) == set(stream.METHODS[:-1]) and
            all(type(value) in (int, float) and isfinite(value) and value > 0 for value in arm.values())
            for arm in costs.values()), 'missing M8 endpoint')
    before, after = costs['S'], costs['T']
    require(before['main-only'] == before['F0'] and before['both'] == before['helper-only'] and
            after['helper-only'] == after['F0'] and after['both'] == after['main-only'], 'factorial interaction')
    ratios = {name: 100 * (after[name] / value - 1) for name, value in before.items()}
    ratios['zero'] = 0.
    require(item['delta_pct'] == ratios and all(isfinite(value) and value > -100 for value in ratios.values()),
            'different M8 ratios')
    return item['delta_pct']


def run(witnesses):
    jobs = forecast.admitted('K2', witnesses)
    gate = verified(path('K2', 'gate.json'), 'HEAD')
    require(all(row['gates']['S'][0] == row['gates']['T'][0] for row in parse(gate)['rows'].values()), 'pattern drift')
    builder = provenance(witnesses['builder'])
    plan, packets = path('K2', 'plan.json'), path('K2', 'packets.json')
    frame = parse(verified(plan, 'HEAD'))
    require(frame['forecast'] == stream.PIN and frame['contract'] == stream.CONTRACT and len(frame['rows']) == 32,
            'wrong K2 registration')
    with forecast.archive(stream.PIN, [*forecast.ARCHIVE, *FILES]) as (root, env):
        require(all(sha((root / name).read_bytes()) == digest for name, digest in
                    builder['evidence']['builder_sha256'].items()), 'M8 export mismatch')
        raw = subprocess.check_output(['tools/model12/cpu.sh', 'ga4', plan, packets, '--power-cap-w', '750',
                                       '--cus', '304'], cwd=root, env=env)
    result = parse(raw)
    require(raw == compact(result) and result['schema'] == 'model12/ga4-prices/1' and result['cohort'] == 'K2' and
            result['plan_sha256'] == jobs['plan_sha256'] and result['packets_sha256'] == jobs['packets_sha256'] and
            result['methods'] == stream.METHODS and result['rows'].keys() == jobs['jobs'].keys() and
            all(result[key] == builder['evidence'][key] for key in ('source', 'service_revision', 'rates_sha256')),
            'partial or different M8 forecast')
    geometry = parse(verified(path('K2', 'screen.json'), 'HEAD'))['d27']['geometry']
    for row in frame['rows']:
        case = row['id']
        project(row, result['rows'][case], jobs['jobs'][case], geometry[case])
    return dict(result, panel='K2', s_only=False, adoption=False, witnesses=witnesses, builder=builder,
                output_sha256=sha(raw), jobs_sha256=sha(compact(jobs)), gate_sha256=sha(gate))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    file = path('K2', 'prices.json')
    if args.write:
        witnesses = dict(registration=forecast.publication(path('K2', 'plan.json')),
                         gate=forecast.publication(path('K2', 'gate.json')),
                         builder=forecast.origin_push(forecast.MODEL, stream.PIN))
    else:
        witnesses = parse(file.read_bytes())['witnesses']
    result = run(witnesses)
    save(file, compact(result), args.write)
    print('K2', len(result['rows']), result['output_sha256'], sha(compact(result)))
