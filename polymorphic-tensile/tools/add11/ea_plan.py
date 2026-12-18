#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.ea_plan [--write] (A24, exposed L3 only, masked CPU)."""

import argparse
from collections import Counter
import subprocess

from add11 import capture, ea_run, forecast, fp8, l3, pa_audit, replay
from graph_origami.evidence import ROOT, git, parse, publish, require, sha, unique, verified
from perfwave9 import trace
from perfwave9.panel import compact


REVEAL = pa_audit.REVEAL
PRICES = '7ba41fb4d256643649c7d3005bfc46925e6add8b'
SOURCES = ('plan.json', 'packets.tsv', 'kernels.json', 'jobs.json', 'gate.json', 'release.json', 'labels.jsonl')
METHODS = ('F0', 'Fp-reuse')


def binaries():
    built = unique((name, digest) for digest, name in
                   (line.split() for line in (capture.DATA / 'ea-build.log').read_text().splitlines()))
    prior = parse(verified(capture.FROZEN, capture.ORIGINAL))['binaries']
    require(built.keys() == prior.keys() - {'control.cpp'} and
            all(built[key] == prior[key] for key in built.keys() - {'probe', 'probe.cpp'}) and
            built['probe.cpp'] == sha((ea_run.PROGRAM / 'probe.cpp').read_bytes()), 'different P3 controls or SDK')
    return built


def prediction(row, arms, transmitted):
    cell = row['cell']
    height, width, depth, step = (cell[key] for key in ('MT0', 'MT1', 'K', 'DU'))
    padded = 2 * row['tiles'] * height * width * (-(-depth // step) * step)
    ga = row['ga']
    require(ga in (2, 3) and cell['batch'] == 1 and row['parts'] == (1 if row['natural'] > 1 else 2) and
            (ga == 3 or max(row['natural'], row['parts']) == 2) and list(arms) == ['S', 'T'], 'outside L3')
    ends = {}
    for arm, item in arms.items():
        main, *helper = item['launches']
        parts = item['gsu']
        require(parts == (row['natural'] if arm == 'S' else row['parts']) == (main['raw'][1] & 0x3fff) and
                main['groups'] == parts * row['tiles'] and len(helper) == int(ga == 2 and parts > 1) and
                item['mode'] == 1 and item['mask'] == 3 and not item['effective'], 'not the protected split')
        planes = (parts - int(ga == 3)) if parts > 1 else 0
        ends[arm] = dict(gsu=parts, workspace=main['space'], partial_bytes=4 * planes * cell['M'] * cell['N'],
                         launches=[dict(groups=entry['groups'], width=entry['width'], packet=entry['sha'])
                                   for entry in item['launches']])
    section = f'GA{ga}/' + ('add' if row['natural'] == 1 else 'remove')
    return dict(cell=section, padded_flops=padded, arms=ends, packets_sha256=sha(compact(arms)),
                partial_delta_bytes_each_way=ends['T']['partial_bytes'] - ends['S']['partial_bytes'],
                prior_pct={method: transmitted[method] for method in METHODS})


def inputs():
    git('merge-base', '--is-ancestor', REVEAL, 'origin/pt/codex-eval11')
    git('merge-base', '--is-ancestor', PRICES, 'origin/pt/codex-cover11')
    raw = {name: replay.blob(REVEAL, 'L3', name) for name in SOURCES}
    hashes = {name: sha(data) for name, data in raw.items()}
    frame, jobs, gate, receipt = (parse(raw[name + '.json']) for name in ('plan', 'jobs', 'gate', 'release'))
    witness = receipt['peers']['codex-cover11']
    path = 'polymorphic-tensile/graph/cover11/held-l3.json'
    prices = subprocess.check_output(['git', 'show', f'{PRICES}:{path}'], cwd=ROOT)
    require(witness['path'] == path and witness['revision'] == PRICES and witness['sha256'] == sha(prices),
            'wrong cover11 commitment')
    document = parse(prices)
    forecast.validate(document)
    audit = parse(verified(l3.RECORD.with_name(l3.RECORD.stem + '-result.json'), pa_audit.JOIN))
    require(audit['evidence']['evaluator'] == REVEAL and audit['evidence']['receipt'] == hashes['release.json'] and
            audit['measured_delta']['sha256'] == hashes['labels.jsonl'] and frame['cohort'] == 'L3' and
            hashes['kernels.json'] == frame['kernels_sha256'] == document['kernels_sha256'] and
            hashes['plan.json'] == jobs['plan_sha256'] == receipt['plan_sha256'] == document['plan_sha256'] and
            hashes['packets.tsv'] == jobs['build']['packets_sha256'] == document['packets_sha256'] == receipt['packets_sha256']
            and gate['run']['jobs_sha256'] == hashes['jobs.json'] and not any(gate['run']['codes']), 'not A18 L3')
    trace.metadata([gate['run'][key] for key in ('before', 'after')])
    frame['kernels'] = parse(raw['kernels.json'])
    labels = unique((row['case'], row) for row in map(parse, raw['labels.jsonl'].splitlines()))
    cases = [row['id'] for row in frame['rows']]
    require(len(cases) == 2000 and cases == list(labels) and labels.keys() == gate['rows'].keys() == jobs['jobs'].keys()
            == receipt['rows'].keys() == document['rows'].keys(), 'incomplete L3 panel')
    tasks, predictions = {}, {}
    with fp8.interface() as (_, wire):
        images = wire.bind(frame, raw['packets.tsv'].decode('ascii'))
        require(sha(wire.pack_input(frame)) == jobs['build']['input_sha256'], 'different typed pack input')
        for row in frame['rows']:
            case = row['id']
            gate_row, item, job = gate['rows'][case], document['rows'][case], jobs['jobs'][case]
            label = labels[case]
            values = dict(zip(document['methods'], item['delta_pct'][forecast.EDIT]['edit'], strict=True))
            require(all(receipt['rows'][case][key] == value for key, value in values.items()) and
                    all(item[field] == row[field] == label[field] for field in
                        ('uid', 'body', 'symbol', 'problem', 'ga', 'natural', 'parts')) and
                    wire.command(row, images[case], ['ST']) == job['command'] and label['pair'] == 'ST' and
                    not gate_row['failed'] and not gate_row['pairs'] and gate_row['gates'].keys() == {'S', 'T'} and
                    all(len(series) == 4 and all(code == 8 for code, _ in series) for series in gate_row['gates'].values()),
                    'changed forecast, job or gate')
            tasks[case] = dict(job, gates=gate_row['gates'])
            pred = predictions[case] = prediction(row, images[case], values)
            require(item['packets_sha256'] == pred['packets_sha256'] and
                    [pred['arms'][arm]['workspace'] for arm in 'ST'] == label['workspace_bytes'] and
                    [len(pred['arms'][arm]['launches']) for arm in 'ST'] == label['launches'], 'launch drift')
    require(sha(compact({key: value['packets_sha256'] for key, value in predictions.items()})) ==
            receipt['registration']['bound_arms_sha256'], 'arm digest drift')
    return dict(jobs=tasks, build=jobs['build']), predictions, hashes


def freeze(write):
    built = binaries()
    jobs, predictions, hashes = inputs()
    build = jobs['build']
    require(build['probe_inputs'] and build['hip'] == built['/opt/rocm/lib/libamdhip64.so'] and
            build['probe_source'] == '252c49c648896b9530ba445ba3e5823ece42d4c3778dbb41008cbba1b049999a',
            'unexpected measurement copy')
    build.update(probe=built['probe'], probe_source=built['probe.cpp'])
    parts = ea_run.batches(predictions)
    for mode, cases in parts.items():
        for case in cases:
            predictions[case]['chunk'] = mode
    counts = Counter(entry['cell'] for entry in predictions.values())
    require(set(counts.values()) == {500}, 'wrong L3 cells')
    record = dict(schema='add11/ea-forecast/1', regime='exposed L3 gfx942 FNUZ batch 1, protected static ST, 750 W',
                  ops=['force GSU=1 if split else 2; retain native kernels and previously published deltas'],
                  nodes=['GlobalSplitU', 'REDUCTION_TRAFFIC', 'GRID_FILL', 'CLOCK', 'TIME'], structural_changes=[],
                  edges=['perf:REDUCTION_TRAFFIC->TIME', 'perf:GRID_FILL->CLOCK', 'perf:CLOCK->TIME'],
                  path='GSU -> logical partial payload; EA request difference / padded FLOPs vs signed log residual',
                  predicted_delta=predictions, measured_delta=None, deployment=False, metrics=ea_run.METRICS,
                  order=['ST', 'TS'] * 3, warm=4, measured=1, units='T minus S logical bytes each way; latency percent',
                  hypothesis='positive Spearman with F0 residual; attenuation with Fp-reuse. No physical bytes inferred.',
                  contract='notes/codex-add11.md:A24', evidence=dict(reveal=REVEAL, peer=PRICES, hashes=hashes),
                  cutoff='2026-12-18T00:55:00-08:00', staged=ea_run.sources(), binaries=built,
                  jobs_sha256=sha(compact(jobs)), counts=counts)
    print('cells', counts, 'chunks', list(map(len, parts.values())), 'bytes', len(compact(jobs)), len(compact(record)))
    publish(ea_run.JOBS, compact(jobs), write)
    publish(ea_run.FROZEN, compact(record), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    freeze(parser.parse_args().write)
