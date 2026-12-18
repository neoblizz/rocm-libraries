#!/usr/bin/env python3
"""Usage: masked python3 -B -m eval12.fabric [--write]. Validate frozen FB endpoints; never fit a rate."""

import argparse
from math import isfinite
import subprocess

from eval10.timed import REGISTRY, blob
from eval11.release import chronology
from eval12 import forecast, plan
from eval12.history import BASE, path
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save


BRANCH = 'origin/pt/codex-fabric12'
EDIT = 'polymorphic-tensile/graph/edits/codex-fabric12-fabric.json'
CALIBRATION = 'graph/fabric12/calibration.json'
ARM = 'F2+GA3+fabric'
PARENT = 'F2+GA3'


def provenance(witness):
    pin = plan.FABRIC
    require(witness['branch'] == BRANCH and witness['revision'] == witness['observed_tip'] == pin, 'wrong F5 publisher')
    chronology(witness)
    git('merge-base', '--is-ancestor', pin, BRANCH)
    raw = blob(pin, EDIT)
    record = parse(raw)
    evidence = record['evidence']
    require(sha(raw) == parse(blob(pin, REGISTRY))[EDIT]['sha256'] and record['deployment'] is False and
            record['method'] == ARM and record['evaluation']['primary'] == plan.CONTRACTS['FB']['primary'] and
            record['evaluation']['seed'] == 12004 and not evidence['phase12_label_inputs'] and
            not evidence['phase12_score_inputs'], 'different fabric experiment')
    manifest = blob(pin, ROOT.name + '/' + evidence['inputs'])
    inputs = parse(manifest)
    require(sha(manifest) == evidence['inputs_sha256'] and inputs['base'] == git('rev-parse', BASE) and
            inputs['parent']['p1'] == forecast.P1 and not any(inputs['phase12_' + key + '_inputs']
            for key in ('panel', 'label', 'score')) and evidence['calibration_sha256'] ==
            sha(blob(pin, ROOT.name + '/' + CALIBRATION)), 'changed or exposed builder inputs')
    hashes = {**inputs['parent']['model'], **inputs['arm'], 'tools/fabric12/cpu.sh': inputs['checks']['tools/fabric12/cpu.sh']}
    for name, digest in hashes.items():
        require(sha(blob(pin, ROOT.name + '/' + name)) == digest, 'builder source drift')
    return dict(edit=EDIT, sha256=sha(raw), evidence=evidence, code=hashes)


def project(row, item, job):
    forecast.check_price(row, item, job, False, expected_method=PARENT)
    require((row['ga'], row['natural'], row['parts']) == (2, 1, 2) and row['wire'] == 'x3f' and
            row['cell']['dtype'] == row['cell']['dtypeB'] == row['out'] == 'f32' and row['release'] == 'Single',
            'non-native GA2 addition')
    before, after = item['cycles']['S'], item['cycles']['T']
    audit = item['fabric']
    require(before[ARM] == before[PARENT] and isfinite(audit['gap']) and audit['gap'] >= 0 and
            audit['elements'] == row['cell']['M'] * row['cell']['N'] and audit['gap'] == max(0., audit['floor'] - audit['paid'])
            and after[ARM] == after[PARENT] + audit['gap'] and audit['delta_cycles'] == after[ARM] - before[ARM],
            'not the frozen one-sided increment')
    return {key: item['delta_pct'][key] for key in ('F0', PARENT, ARM, 'zero')}


def run(witnesses):
    config = forecast.admitted('FB', witnesses)
    builder = provenance(witnesses['builder'])
    paths = [path('FB', name) for name in ('plan.json', 'kernels.json', 'packets.tsv')]
    frame = parse(verified(paths[0], 'HEAD'))
    require(frame['forecast'] == plan.FABRIC and frame['contract'] == plan.CONTRACTS['FB'] and len(frame['rows']) == 1024,
            'different contract')
    with forecast.archive(plan.FABRIC, [*forecast.ARCHIVE, CALIBRATION]) as (root, env):
        require(all(sha((root / name).read_bytes()) == digest for name, digest in builder['code'].items()),
                'unverified F5 export')
        raw = subprocess.check_output(['tools/fabric12/cpu.sh', 'pricing', *paths, '--power-cap-w', '750', '--cus', '304'],
                                      cwd=root, env=env)
    result = parse(raw)
    require(compact(result) == raw and result['schema'] == 'model12/prices/1' and result['deployment'] is False and
            result['plan_sha256'] == config['plan_sha256'] and result['kernels_sha256'] == frame['kernels_sha256'] and
            result['packets_sha256'] == config['packets_sha256'] and result['rows'].keys() == config['jobs'].keys() and
            all(result[key] == builder['evidence'][key] for key in ('calibration_sha256', 'policy_sha256')),
            'different builder roster or calibration')
    for row in frame['rows']:
        case = row['id']
        project(row, result['rows'][case], config['jobs'][case])
    return dict(result, panel='FB', s_only=False, adoption=False, witnesses=witnesses, builder=builder,
                output_sha256=sha(raw), jobs_sha256=sha(compact(config)),
                gate_sha256=sha(verified(path('FB', 'gate.json'), 'HEAD')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    file = path('FB', 'prices.json')
    if args.write:
        witnesses = dict(registration=forecast.publication(path('FB', 'plan.json')),
                         gate=forecast.publication(path('FB', 'gate.json')),
                         builder=forecast.origin_push(BRANCH, plan.FABRIC))
    else:
        witnesses = parse(file.read_bytes())['witnesses']
    result = run(witnesses)
    require(len(compact(result)) < 5_000_000, 'oversized forecast')
    save(file, compact(result), args.write)
    print('FB', len(result['rows']), result['output_sha256'], sha(compact(result)),
          sum(row['fabric']['gap'] > 0 for row in result['rows'].values()), 'binding gaps')
