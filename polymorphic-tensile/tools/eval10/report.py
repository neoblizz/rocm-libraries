#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval10.report E|F|G|L|L2 [--write]  # public replay"""

import argparse
from statistics import median

from eval10 import gate, panel, score, timed
from graph_origami.evidence import ROOT, encode, parse, require, sha, verified
from perfwave9.panel import compact, save
from perfwave9.trace import decode, metadata


def check_gates(evidence, blind):
    require(not evidence['gate_fingerprint_changes'], 'quarantined fingerprint change')
    for run in ('rows', 'replicates'):
        for case, observation in evidence[run].items():
            batch = evidence['batches'][observation['batch']]
            require(batch['replicate'] == (run == 'replicates') and not observation['failed']
                    and set(observation['gates']) == {'S', 'T'} and all(len(gates) == 4 and
                        all(len(check) == 2 and check[0] == 8 for check in gates) for gates in observation['gates'].values()),
                    'unverified gates')
            require(observation['gates'] == blind['rows'][case]['gates'] == evidence['rows'][case]['gates'],
                    f'quarantined {run} fingerprint change: {case}')


def coverage(frame, receipt, pin):
    group = frame['cohort']
    record = panel.price_coverage(frame, receipt['peer']['joint'][group], receipt['rows'], receipt['fallback_reasons'], {})
    files = {}
    names = ['census', 'screen', 'coverage']
    if group == 'L2':
        names.append('kernels')
    for name in names:
        path = timed.path('L' if name == 'census' else group, name + '.json')
        relative = path.relative_to(ROOT).as_posix()
        digest = sha(verified(path, pin))
        expected = sha(compact(record)) if name == 'coverage' else frame[name + '_sha256']
        require(digest == receipt['staged'][relative] == expected, 'L coverage drift')
        files[relative] = digest
    return dict(**record['summary'], files=files)


def inputs(group):
    raw = timed.path(group, 'trace.json').read_bytes()
    evidence = parse(raw)
    start, end = evidence['start'], evidence['end']
    pin = start['commit']
    frame = panel.plan(group)
    release = verified(timed.path(group, 'release.json'), pin)
    receipt = parse(release)
    metadata([start['before'], end['after']])
    require(start['mode'] == receipt['panel'] == group and start['gpus'] == gate.GPUS
            and start['initial'] == end['codes'] == [0] * 8 and start['freeze'] == sha(release)
            and receipt['decision'] == 'released' and receipt['plan_sha256'] == panel.plan_digest(frame)
            and receipt['peer']['joint'][group] == start['prices'] and tuple(receipt['methods']) == score.METHODS[group]
            and receipt['replicate'] == sorted(evidence['replicates']), 'wrong evidence')
    timed.ordering(group, receipt, start['publication'])
    commands = verified(timed.path(group, 'jobs.json'), pin)
    require(sha(commands) == gate.PANELS[group][0] == start['jobs_sha256'], 'job drift')
    jobs = parse(commands)['jobs']
    blind = verified(timed.path(group, 'gate.json'), pin)
    require(sha(blind) == timed.GATES[group], 'wrong blind fingerprints')
    check_gates(evidence, parse(blind))
    labels = score.observations(frame, evidence, receipt['rows'])
    for row, label in zip(frame['rows'], labels):
        case = row['id']
        identity, arms, pairs = decode(jobs[case]['command'])
        require(case == identity == label['case'] and pairs == ['ST'], 'different contrast')
        label.update(problem=row['problem'], macro=row['macro'], ga=row['ga'], tiles=row['tiles'],
                     workspace_bytes=[int(arms[arm][1]) for arm in 'ST'], launches=[len(arms[arm][2]) for arm in 'ST'])
        if group in ('F', *panel.LIBRARY):
            label['native_fallback'] = case in receipt['native_fallback']
            label['conditional_after_stock_refusal'] = case in receipt['stock_refusals']
        if group in panel.LIBRARY:
            label.update(logic_file=row['logic_file'], family=row['logic_file'].split('/')[1],
                         dtype=row['cell']['dtype'], out=row['out'], input_output=row['cell']['dtype'] + '/' + row['out'],
                         layout=row['layout'], size_class=row['size_class'], macro_class=row['macro_class'])
    source = dict(commit=pin, trace_sha256=sha(raw), release_sha256=sha(release), forecast_sha256=start['prices'],
                  forecast_commit=receipt['peer']['revision'], primary_observations=len(labels),
                  ledger_events=len(evidence['ledger']), pattern_check_changes=len(evidence['gate_fingerprint_changes']))
    if group == 'G':
        source.update(first_pass_observations=len(labels), primary_observations=len(score.confirmation_population(labels)))
    if group in panel.LIBRARY:
        source['coverage'] = coverage(frame, receipt, pin)
        windows = evidence['windows']
        require(windows['end_bracket'] == timed.completion(windows['clock_bracket_s'], end['ended']), 'L end bracket')
    return labels, source, evidence['windows']


def edit(group, report, score_hash):
    stem = 'graph/eval10/' + group.lower() + '-'
    plan = panel.REGISTRATIONS[group][0].relative_to(ROOT).as_posix()
    source = report['source']
    methods = score.METHODS[group]
    nodes = ['USO', 'GlobalSplitU', 'SummationSplit', 'WORKSPACE', 'GRID_FILL', 'REDUCTION_TRAFFIC', 'TIME']
    edges = ['req:SummationSplit->WORKSPACE', 'perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME',
             'perf:SummationSplit->REDUCTION_TRAFFIC', 'perf:REDUCTION_TRAFFIC->TIME']
    if group in ('F', *panel.LIBRARY):
        nodes.append('EXTRA_LAUNCH')
        edges.extend(['perf:SummationSplit->EXTRA_LAUNCH', 'perf:EXTRA_LAUNCH->TIME'])
    regime = {'E': 'GA3 inline, natural g=1,2,4,8', 'F': 'GA2 PostGSU, batch>1 or max dimension>65536',
              'G': 'GA3 pressure-clock confirmation; primary 1->2, 2/4/8->1; separate forced 1->4 and 1->8',
              **dict.fromkeys(panel.LIBRARY, '304-CU GridBased and Equality, GA2 1->2 and GA3 1->2 or 2/4/8->1; batch 1')}[group]
    ops = dict(gsu_strict='Keep incumbent; set GlobalSplitU=2 if natural==1 else 1; USO1 both arms',
               weight='GRID_FILL->TIME: F2 plus incremental resident refills on the main frontier')
    extra = {}
    if group in ('G', *panel.LIBRARY):
        ops['weight'] = 'Pressure clock on native post (Fp vs F0); secondary identical refill charge on F2 and Fp'
    if group == 'G':
        ops['gsu_strict'] = 'Keep incumbent; set GlobalSplitU to registered parts; USO1 both arms'
        extra['forced_cells'] = {cell: item['key_secondary'] for cell, item in report['cells'].items()
                                 if item['population'] == 'forced secondary'}
    if group in panel.LIBRARY:
        extra.update(coverage=source['coverage'], composition_secondary=report['composition_secondary'],
                     restricted=report['restricted'])
    if group == 'L2':
        extra['descriptive_only'] = report['regularity']
    decisions = {cell: {name: audit['s94']['qualified'] for name, audit in detail['methods'].items()
                        if audit['s94']['passed']} for cell, detail in report['cells'].items()}
    return dict(schema='eval10/edit/1', architecture='gfx942', regime=f'Panel {group}; 750 W; strict USO1; {regime}',
                panel=plan, nodes=nodes, edges=edges, structural_changes=[],
                ops=ops,
                predicted_delta=dict(file=stem + 'release.json', sha256=source['release_sha256'],
                                     key='rows[case]; methods', path='graph_paths', units='100 * (T / S - 1)',
                                     methods=methods, original_sha256=source['forecast_sha256'],
                                     original_commit=source['forecast_commit']),
                measured_delta=dict(files=[stem + 'labels.jsonl'], sha256=source['labels_sha256'],
                                    key='case, observed; first-pass median of paired block ratios',
                                    units='100 * (T / S - 1)', primary=report['inference'],
                                    key_secondary=report['key_secondary'], report_sha256=score_hash, **extra),
                recovery=dict(cost='workspace_bytes and launches in S,T order per case; no new kernel; no retuning',
                              guard='S9.4: >2 between-run floors and >=.8 held-out precision on >=20 calls in cell',
                              qualified_by_cell=decisions, decision='No dispatch change; keep incumbent outside guard.'),
                evidence=[stem + 'trace.json', stem + 'score.json', 'tools/eval10/score.py:evaluate',
                          'notes/codex-eval10.md'])


def publish(group, write=False):
    labels, source, windows = inputs(group)
    output = b''.join(map(compact, labels))
    source['labels_sha256'] = sha(output)
    result = score.evaluate(group, labels)
    result.update(source=source, timing={key: windows[key] for key in ('first_batch_bracket', 'suite_s',
                  'including_locks_s', 'idle_pct', 'including_locks_idle_pct', 'mean_busy_pct', 'ptq')})
    if group in panel.LIBRARY:
        result['timing']['end_bracket'] = windows['end_bracket']
    result['noise']['median_within_sd_pp'] = median(row['first']['sd_pp'] for row in labels)
    body = encode(result)
    save(timed.path(group, 'labels.jsonl'), output, write)
    save(timed.path(group, 'score.json'), body, write)
    save(ROOT / f'graph/edits/codex-eval10-{group.lower()}.json', encode(edit(group, result, sha(body))), write)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=gate.PANELS)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = publish(args.group, args.write)
    for field in ('inference', 'key_secondary', 'noise', 'timing'):
        print(field, result[field])
    if 'regularity' in result:
        print('regularity', result['regularity'])
    print('score', sha(encode(result)))
