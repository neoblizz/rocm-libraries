#!/usr/bin/env python3
"""Usage: masked python3 -B -m eval12.forecast SG|ST|LK [--screen-s] [--write]. Pinned builder only."""

import argparse
from contextlib import contextmanager
from math import isfinite
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from eval10 import panel
from eval10.release import origin_push
from eval10.timed import REGISTRY, blob
from eval11.release import chronology
from eval12 import plan, pool
from eval12.history import BASE, DATA, path
from graph_origami.evidence import ROOT, git, parse, require, sha, unique, verified
from perfwave9.panel import compact, save


MODEL = 'origin/pt/codex-model12'
P1 = '671aebfb541c9d06cd49a7b6486f2d839fb74770'
EDIT = 'polymorphic-tensile/graph/edits/codex-model12-p1.json'
POLICY = 'graph/pricing/mi300x.json'
ARCHIVE = ['tools', 'graph/graph-v2.json', 'graph/origami', 'graph/busyrate9', 'graph/ga3-10/refill.json',
           'graph/cover11/fp8-array-rates.json', 'graph/eval11/l4-plan.json', 'graph/eval10/l-census.json',
           'graph/cover11/census.json', 'graph/codex-tcov11/residual-census.json',
           'graph/codex-tcov11/mixed-dense.json', 'graph/codex-tcov11/equality-dense.json',
           'graph/codex-tcov11/epilogue-dense.json', POLICY]


def publication(file):
    name = file.relative_to(ROOT.parent).as_posix()
    pin = git('log', '--diff-filter=A', '--format=%H', '--', name)
    require(len(pin) == 40 and verified(file, pin) == verified(file, 'HEAD'), 'missing or amended ' + name)
    return origin_push(pool.branch(file.name.split('-')[0].upper()), pin)


def observe(group):
    if group == 'SG2':
        from sweep12p import sign
        return dict(registration=publication(path(group, 'plan.json')), gate=publication(path(group, 'gate.json')),
                    builder=origin_push(sign.BRANCH, sign.PIN))
    return dict(registration=publication(path(group, 'plan.json')), gate=publication(path(group, 'gate.json')),
                builder=origin_push(MODEL, P1))


def admitted(group, witnesses):
    config = pool.checked(group)
    registration, gate = (witnesses[name] for name in ('registration', 'gate'))
    require(registration['branch'] == gate['branch'] == pool.branch(group) and
            chronology(registration)[1] <= chronology(gate)[1], 'unpublished registration or gate')
    record = parse(verified(path(group, 'gate.json'), gate['revision']))
    run = record['run']
    git('merge-base', '--is-ancestor', registration['revision'], run['commit'])
    git('merge-base', '--is-ancestor', run['commit'], gate['revision'])
    for file in pool.files(group):
        if file.parent == path(group, 'plan.json').parent:
            require(record['snapshot'][str(file.relative_to(ROOT))] == sha(verified(file, registration['revision'])),
                    'gate snapshot differs from registration')
    if pool.sweep(group):
        pool.validate_pci(record['pci'])
    require(run['codes'] == [0] * len(pool.lanes(group)) and run['jobs_sha256'] == sha(compact(config)) and
            record['rows'].keys() == config['jobs'].keys() and not record['replicates'], 'incomplete admission')
    for item in record['rows'].values():
        require(not item['failed'] and not item['pairs'] and item['gates'].keys() == {'S', 'T'} and
                all(len(values) == 4 and all(code == 8 for code, bits in values) for values in item['gates'].values()),
                'blind gate veto')
    return config


def provenance(witness):
    require(witness['branch'] == MODEL and witness['revision'] == witness['observed_tip'] == P1 and
            P1.startswith(plan.P1), 'wrong M2 forecaster')
    chronology(witness)
    git('merge-base', '--is-ancestor', P1, MODEL)
    raw = blob(P1, EDIT)
    require(sha(raw) == parse(blob(P1, REGISTRY))[EDIT]['sha256'], 'builder freeze missing')
    evidence = parse(raw)['evidence']
    require(not evidence['phase12_label_inputs'] and evidence['base'] == git('rev-parse', BASE), 'builder inputs')
    for name, digest in evidence['builder_sha256'].items():
        require(sha(blob(P1, 'polymorphic-tensile/' + name)) == digest, 'builder source drift')
    return dict(edit=EDIT, sha256=sha(raw), evidence=evidence)


@contextmanager
def archive(pin, names):
    require(Path('/dev/dxg').samefile('/dev/null'), 'mask dxg before running a builder')
    with TemporaryDirectory(dir=DATA) as directory:
        root = Path(directory) / ROOT.name
        files = [f'{ROOT.name}/{name}' for name in names]
        files.append('projects/hipblaslt/tensilelite/tensilelite/ExecutionPolicy.py')
        with subprocess.Popen(['git', 'archive', pin, '--', *files], cwd=ROOT.parent, stdout=subprocess.PIPE) as source:
            subprocess.run(['tar', '-x', '-C', directory], stdin=source.stdout, check=True)
            require(source.wait() == 0, 'incomplete builder export')
        logic = parse((root / 'graph/eval10/l-census.json').read_bytes())['base']
        require(logic.startswith('projects/hipblaslt/') and git('rev-parse', 'HEAD:' + logic) ==
                git('rev-parse', pin + ':' + logic), 'different gfx942 logic tree')
        target = root.parent / logic
        target.parent.mkdir(parents=True, exist_ok=True)
        target.symlink_to(ROOT.parent / logic, target_is_directory=True)
        env = dict(os.environ, GIT_DIR=git('rev-parse', '--absolute-git-dir'), GIT_WORK_TREE=directory,
                   GIT_OPTIONAL_LOCKS='0', PYTHONDONTWRITEBYTECODE='1')
        yield root, env


def packets_for(text, cases):
    return b''.join(line for line in text.splitlines(keepends=True) if line.split(None, 1)[0].decode('ascii') in cases)


def split(frame, kernels, packets, extension):
    if len(frame['extensions']) == 1:
        return compact(frame), kernels, packets
    parent = dict(frame)
    panel.attach_kernels(parent, kernels)
    child = plan.frame_for(parent, extension)
    reduced = compact(child.pop('kernels'))
    cases = {row['id'] for row in child['rows']}
    subset = packets_for(packets, cases)
    child.update(extensions=[extension], packets_sha256=sha(subset),
                 replicate=[case for case in frame['replicate'] if case in cases])
    return compact(child), reduced, subset


def run_p1(root, env, payload, screen):
    names = ['plan.json', 'kernels.json', 'packets.tsv']
    inputs = [root.parent / name for name in names]
    for file, raw in zip(inputs, payload, strict=True):
        file.write_bytes(raw)
    extension = parse(payload[0]).get('extension')
    prefix = ['tools/model12/cpu.sh', 'pricing']
    if extension == 'b9g':
        from sweep12p.gradient import route
        require(not screen and parse(payload[0])['cohort'] == 'P19', 'not the B9 panel')
        env = env.copy()
        prefix = route(root, env)
    if extension == 'b4e':
        from sweep12p.auxiliary import route
        require(not screen and parse(payload[0])['cohort'] == 'P17', 'not the B8 panel')
        env = env.copy()
        prefix = route(root, env)
    if extension == 'b1':
        from sweep12p.b1 import route
        env = env.copy()
        prefix = route(root, env, parse(payload[0])['cohort'])
    if extension == 'x3s' and parse(payload[0]).get('history', {}).get('C20'):
        from sweep12p.x3eq import route
        env = env.copy()
        prefix = route(root, env)
    if extension in ('x4e', 'x4p'):
        from sweep12p.equality import route
        env = env.copy()
        prefix = route(root, env, extension)
    command = [*prefix, *inputs, '--power-cap-w', '750', '--cus', '304']
    raw = subprocess.check_output(command + (['--screen-s'] if screen else []), cwd=root, env=env)
    result = parse(raw)
    expected = 'model12/screen-s/1' if screen else 'model12/prices/1'
    hashes = dict(zip(names, map(sha, payload), strict=True))
    require(raw == compact(result) and result['schema'] == expected and result['deployment'] is False and
            result['policy_sha256'] == sha((root / POLICY).read_bytes()) and
            result['plan_sha256'] == hashes['plan.json'] and result['packets_sha256'] == hashes['packets.tsv'],
            'inconsistent builder output')
    return result['rows'], dict(inputs=hashes, output_sha256=sha(raw))


def check_price(row, item, job, screen, *, expected_method=None):
    require(all(row[key] == item[key] for key in ('uid', 'problem', 'body')) and
            job['packets_sha256'] == item['packets_sha256'], 'mismatched incumbent or launch packet')
    if screen:
        require(set(item) == {'uid', 'problem', 'body', 'packets_sha256', 's_f0_cycles', 's_f0_us', 'long_ga3'} and
                isfinite(item['s_f0_cycles']) and item['s_f0_cycles'] > 0 and
                item['s_f0_us'] == item['s_f0_cycles'] / 2100 and
                item['long_ga3'] is (item['s_f0_cycles'] >= 262144), 'not S-only or wrong long cut')
        return
    require(all(row[key] == item[key] for key in ('ga', 'natural', 'parts')), 'different edit')
    costs = item['cycles']
    require(costs.keys() == {'S', 'T'} and costs['S'].keys() == costs['T'].keys() and
            {'F0', 'Fp', 'F2', 'F2+GA3'} <= costs['S'].keys() and 'zero' not in costs['S'], 'method roster')
    for endpoint in costs.values():
        require(all(type(value) in (int, float) and isfinite(value) and value > 0 for value in endpoint.values()),
                'missing endpoint')
    delta = {name: 100 * (costs['T'][name] / value - 1) for name, value in costs['S'].items()}
    delta['zero'] = 0.
    method = expected_method or ('Fp8' if row['ga'] == 3 else 'F0')
    if expected_method is None and row.get('wire') == 'x2i' and row['ga'] == 3:
        method = 'Fp'
    if expected_method is None and row.get('wire') == 'x3f':
        method = 'F2+GA3'
    if row.get('wire') == 'b9g':
        from sweep12p.gradient import supply
        offer, _ = supply()
        method = 'F0+B'
        require(expected_method in (None, method) and row in offer['rows'] and item['base_method'] == 'F0'
                and item['profile'] == offer['inputs']['profile'] and set(item['b_service']) == {'S', 'T'}
                and all(costs[arm][method] == costs[arm]['F0'] + item['b_service'][arm]['cycles'] > costs[arm]['F0']
                        for arm in 'ST'), 'missing or changed gradient endpoint bill')
    if row.get('wire') == 'b4e':
        from sweep12p.auxiliary import supply
        method = 'F0+E'
        require(expected_method in (None, method) and row in supply()[0]['rows'] and item['base_method'] == 'F0'
                and item['rate_sha256'] == supply()[1]['rates'] and set(item['e_service']) == {'S', 'T'} and
                all(costs[arm][method] == costs[arm]['F0'] + item['e_service'][arm]['cycles'] > costs[arm]['F0']
                    for arm in 'ST'), 'missing or changed E endpoint bill')
    require(item['delta_pct'] == delta and all(isfinite(value) and value > -100 for value in delta.values()) and
            item['default'] == method and item['predicted_delta'] == delta[method] and item['path'],
            'non-reproducing delta or abstention, not zero')


def forecast(group, screen, witnesses):
    config = admitted(group, witnesses)
    if group == 'SG2':
        from sweep12p import sign
        require(not screen, 'SG2 always uses both endpoints')
        return sign.prices(config, witnesses)
    builder = provenance(witnesses['builder'])
    frame = parse(verified(path(group, 'plan.json'), 'HEAD'))
    kernels = verified(path(group, 'kernels.json'), 'HEAD')
    packets = verified(path(group, 'packets.tsv'), 'HEAD')
    require((group == 'LK') == screen and frame['forecast'] == plan.P1, 'LK requires S-only parent screening')
    calls, outputs = {}, []
    with archive(P1, ARCHIVE) as (root, env):
        require(all(sha((root / name).read_bytes()) == digest for name, digest in
                    builder['evidence']['builder_sha256'].items()), 'unverified executable export')
        for extension in frame['extensions']:
            payload = split(frame, kernels, packets, extension)
            rows, calls[extension] = run_p1(root, env, payload, screen)
            require(rows.keys() == {row['id'] for row in frame['rows'] if row['wire'] == extension}, 'partial output')
            outputs.extend(rows.items())
    results = unique(outputs)
    for row in frame['rows']:
        check_price(row, results[row['id']], config['jobs'][row['id']], screen)
    return dict(schema='eval12/prices/1', panel=group, s_only=screen, adoption=False, witnesses=witnesses,
                builder=builder, calls=calls, jobs_sha256=sha(compact(config)), plan_sha256=sha(compact(frame)),
                gate_sha256=sha(verified(path(group, 'gate.json'), 'HEAD')), packets_sha256=sha(packets), rows=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group')
    parser.add_argument('--screen-s', action='store_true')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    require(pool.sweep(args.group) or args.group in ('SG', 'ST', 'LK'), 'unknown forecast')
    file = path(args.group, 's-only.json' if args.screen_s else 'prices.json')
    witnesses = observe(args.group) if args.write else parse(file.read_bytes())['witnesses']
    result = forecast(args.group, args.screen_s, witnesses)
    raw = compact(result)
    require(len(raw) < 5_000_000, 'oversized forecast')
    save(file, raw, args.write)
    print(file.name, len(result['rows']), sha(raw), 'bytes', len(raw))


if __name__ == '__main__':
    main()
