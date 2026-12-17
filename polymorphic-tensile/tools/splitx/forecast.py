#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:$HOME/pt-data/codex-splitx/ext/py python3 -B -m splitx.forecast --gate PIN [--write]."""

import argparse
from collections import Counter
import contextlib
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import graph_core as core
from graph_origami import backend, extensions, switched
from graph_origami.evidence import BASE as STOCK, GRAPH, ROOT, encode, git, parse, publish, require, sha, verified
from splitx.audit import DEADLINE, TARGET, assemble, folder, pending, published
from splitx.protocol import DATA, OUT, PANEL, PLAN, allocation, canonical, command, plan, uid_number
from splitx.register import BASE, EDITS, FIELDS, LEDGER, METHODS, STRATA, WORKERS, blob, graph_record
from splitx.replay import replay
from splitx.trace import packet
from splitx.workspace import ARTIFACT


STEERING = '197e589ca2cac8180f5b05c68aacb6ec0911f933'
LEDGER_HASH = 'f2459165af1a7c879fa8daf04d8913a2b4274d91a494da4fd74b8514a7137a29'
REVIEW = '64b8e935a3387cdb2ef6708d451d3d94566695f5'
DEMAND = '666e90adc6eb3c51b1d9f2e98402123479daa4bd'
FREEZE = OUT / 'freeze.json'
EDIT = EDITS / 'codex-splitx-frozen.json'
NATIVE = ('stock', 'fixup', 'all')
SOURCE = ('tools/graph_core.py', GRAPH, switched.P3, 'graph/origami/constants.json', *(
    'tools/graph_origami/' + module + '.py' for module in ('backend', 'evidence', 'extensions', 'panel', 'switched')))
DRIVERS = ('forecast', 'workspace', 'register', 'audit', 'trace', 'replay', 'protocol', 'collect', 'prepare', 'clock', 'score')


def cross_check(frame):
    raw = blob(DEMAND, 'graph/origami/demand/panel.json')
    require(sha(raw) == '36b76b69698f9194f3bd8e36961a00c5136b0cd3d9b3813db5f47ef4387196f0', 'peer panel')
    peer = parse(raw)
    aliases = [alias for kernel in peer['kernels'].values() for alias in kernel['aliases']]
    release = peer['device']['host']['library/libhipblaslt.so']
    require(peer['exposure']['split_plan_sha256'] == PLAN and len(peer['rows']) == len(peer['kernels']) == 111,
            'incomplete peer registration')
    bodies = {row['text'] for row in peer['rows']}
    require(len(bodies) == 111 and bodies.isdisjoint(text(frame, row) for row in frame['rows']), 'peer body alias')
    require({uid_number(item['uid']) for item in aliases}.isdisjoint(uid_number(row['uid']) for row in frame['rows'])
            and {item['symbol'] for item in aliases}.isdisjoint(row['symbol'] for row in frame['rows']), 'peer alias')
    for name in ('macro', 'problem'):
        require({item[name] for item in peer['rows']}.isdisjoint(row[name] for row in frame['rows']), 'peer ' + name)
    require(release != frame['panels']['gfx942']['libraries']['library/libhipblaslt.so'], 'need same-release index check')
    return dict(panel=DEMAND, sha256=sha(raw), release=release, bodies=len(bodies), aliases=len(aliases),
                overlaps=dict(uids=0, symbols=0, bodies=0, problems=0, macros=0))


def admission(frame):
    raw = blob(STEERING, LEDGER)
    require(sha(raw) == LEDGER_HASH, 'wrong ledger')
    admit = blob(STEERING, 'tools/steer5/exposure_ledger.py')
    review = blob(REVIEW, 'tools/codex_review_history6.py')
    missing = subprocess.check_output([sys.executable, '-B', '-', '--steering', STEERING], input=review, cwd=ROOT)
    require(all(not any(counts.values()) for counts in parse(missing).values()), 'historical exposure gaps')
    reports = {}
    with TemporaryDirectory() as directory:
        ledger = Path(directory) / 'ledger.json'
        ledger.write_bytes(raw)
        for arch, panel in frame['panels'].items():
            path = OUT / f'CANDIDATES-{arch}.json'
            release = panel['libraries']['library/libhipblaslt.so']
            expected = [{key: row[key] for key in FIELDS} | dict(build=release, declared_soft=[])
                        for row in frame['rows'] if row['arch'] == arch]
            require(verified(path, PANEL) == encode(expected), 'unregistered identity')
            report = subprocess.check_output([sys.executable, '-B', '-', 'admit', path, '--ledger', ledger,
                                              '--ledger-sha256', LEDGER_HASH, '--release', release],
                                             input=admit, cwd=ROOT).decode().splitlines()
            require(report[0] == f'{len(expected)} candidates: 0 VIOLATION, 0 UNDECLARED-SOFT, 0 warning, 0 info',
                    'exposure screen failed')
            reports[arch] = dict(report=report, candidates_sha256=sha(encode(expected)), release=release)
    return dict(ledger=STEERING, ledger_sha256=LEDGER_HASH, admit_sha256=sha(admit), reports=reports,
                reviewer=REVIEW, reviewer_sha256=sha(review), missing=parse(missing), demand=cross_check(frame))


def text(frame, row):
    return frame['panels'][row['arch']]['kernels'][row['uid']]['abi']['text_sha256']


def support(frame, gate):
    def counts(rows):
        keep = [row for row in rows if row['id'] in gate['passed']]
        count = len({row['uid'] for row in keep})
        return dict(registered=len(rows), passed=len(keep), uids=count, bodies=len({text(frame, row) for row in keep}),
                    refused=Counter(gate['refused'][row['id']] for row in rows if row['id'] in gate['refused']),
                    pending=sum(row['id'] in gate['pending'] for row in rows),
                    mde_uid=0.296 * math.sqrt(9 / count) * (1 + 0.841621 / 1.959964) if count else None)

    result = {}
    for arch in WORKERS:
        rows = [row for row in frame['rows'] if row['arch'] == arch]
        result[arch] = dict(overall=counts(rows), **{
            name: counts([row for row in rows if row['stratum'] == name]) for name in STRATA})
    return result


def runtime(revision):
    module = backend.binding(revision)
    return dict(revision=revision, binding_sha256=sha(Path(module._pyorigami.__file__).read_bytes()),
                trees={tree: git('rev-parse', f'{revision}:{tree}') for tree in backend.TREES})


def additions(frame, gate):
    accepted = set(gate['passed'])
    return accepted if gate['track'] == 'L' else accepted.intersection(pending(frame))


def stock(frame, gate):
    graph = parse(verified(GRAPH, BASE))
    result = {}
    new = additions(frame, gate)
    for row in frame['rows']:
        if row['id'] in new:
            kernel = frame['panels'][row['arch']]['kernels'][row['uid']]['recipe']
            result[row['id']] = backend.predict(row['edit'], kernel, row['cell'], base_edit=row['base'], graph=graph)
    return dict(build=runtime(STOCK), rows=result)


def check_launch(frame, row, cell, parts, launch):
    word = int(command(frame, row)[13])
    domains, group = word >> 16 & 63, word >> 22
    mapping = dict(wgm=word & 65535, wgmxcc=domains, wgmxccchunk=group // domains if domains > 1 else 0,
                   wgmxccsplitk=0)
    require(cell['GSU'] == launch['parts'] == parts and launch['grid'] == row['tiles'] * parts
            and cell['uso'] == 1 and cell['GA'] == 2 and not cell['GSUC'] and not cell['GSUWGMRR']
            and launch['mapping'] == mapping and not any(launch['stagger'].values())
            and not launch['dynamic'] and not launch['work_stealing']
            and launch['reduction'] == ('parallel' if parts > 1 else None), 'graph/packet discrepancy')


def endpoint(frame, row, kernel, cell, parts, reference):
    api = backend.binding(extensions.NATIVE)
    spec = backend.arguments(kernel, cell)
    inputs = backend.native(spec, revision=extensions.NATIVE)
    launch, flags = extensions.resolved_launch(cell, kernel)
    launch['warm'] = True
    check_launch(frame, row, cell, parts, launch)
    disabled = api.estimate_with_mechanisms(*inputs, api.mechanisms_t())
    require(not flags and sha(encode(spec)) == reference['input_sha256'] and reference['effective_su'] == 0
            and disabled.cycles == disabled.stock_cycles == api.compute_total_latency(*inputs) == reference['cycles']
            and backend.valid_cost(disabled.cycles), 'changed stock price, input or unresolved launch')
    costs, diagnostics = {'stock': reference['cycles']}, {}
    for method in ('fixup', 'all'):
        result = api.estimate_with_mechanisms(*inputs, extensions.options(api, launch, method))
        require(result.stock_cycles == disabled.cycles and backend.valid_cost(result.cycles), 'invalid estimate')
        costs[method] = result.cycles
        info = extensions.observations(result, cell, method, launch)
        partials = row['tiles'] * parts if parts > 1 else 0
        require(info['partial_reads'] == info['partial_writes'] == partials and math.isclose(
            info['partial_bytes'], 2 * row['workspace'] if parts > 1 else 0, rel_tol=1.e-12), 'wrong split payload')
        diagnostics[method] = info
    return dict(input_sha256=reference['input_sha256'], cycles=costs, stock_launch=reference['launch'],
                launch=launch, diagnostics=diagnostics)


def price(frame, row, capture, control, graph, constants):
    kernel = frame['panels'][row['arch']]['kernels'][row['uid']]['recipe']
    expected = [packet(frame, row, arm, post)[2] for arm, post in ((0, 0), (1, 0), (1, 1))]
    require(all(capture[key] == row[key] for key in ('uid', 'index', 'symbol'))
            and capture['packets'] == expected and capture['workspace'] == allocation(row)
            and control['uid'] == kernel['uid'] == row['uid'] and not control['refusal'], 'unbound endpoint')
    left, right, *_ = backend.close(kernel, row['cell'], row['base'], row['edit'], graph, revision=extensions.NATIVE)
    before = endpoint(frame, row, kernel, left, 1, control['before'])
    after = endpoint(frame, row, kernel, right, row['parts'], control['after'])
    cycles = {method: after['cycles'][method] - before['cycles'][method] for method in NATIVE}
    pct = {name: 100 * change / before['cycles'][name] for name, change in cycles.items()}
    tiles, slots, parts = row['tiles'], row['slots'], row['parts']
    rounds = math.ceil(parts * tiles / slots) / (parts * math.ceil(tiles / slots))
    pct.update(zero=0., p3_structure=switched.previous_price(left, right, constants), rounds=100 * (rounds - 1))
    require(pct['stock'] == control['delta_pct'] and set(pct) == set(METHODS)
            and all(math.isfinite(value) and value > -100 for value in pct.values()), 'unpaired forecast')
    return dict(uid=row['uid'], index=row['index'], symbol=row['symbol'], text_sha256=text(frame, row),
                lane=capture['lane'], capture_sha256=sha(encode(capture)), packets=expected,
                closure=control['closure'], changed=control['changed'], before=before, after=after,
                delta_cycles=cycles, delta_pct=pct, ratio={name: 1 + change / 100 for name, change in pct.items()})


def document(frame, gate, gate_pin, model_pin):
    track = gate['track']
    previous = None
    if track == 'P':
        published(gate_pin, gate['prior'])
        previous = canonical(verified(FREEZE, gate['prior']))
        require(previous['model_pin'] == model_pin and previous['pending'] == sorted(pending(frame)),
                'wrong frozen method or addition frame')
    published(model_pin, previous['gate_pin'] if previous else gate_pin)
    drivers = {name: sha(verified(f'tools/splitx/{name}.py', model_pin)) for name in DRIVERS}
    source = {name: sha(verified(name, BASE)) for name in SOURCE}
    history = replay()
    screen = admission(frame)
    prior = {name: entry['value'] for name, entry in core.PRIOR_CONSTANTS.items()}
    prior.update(parse(verified(switched.P3, BASE))['p3_constants'])
    graph = parse(verified(GRAPH, BASE))
    env = dict(os.environ, PYTHONPATH=f'{ROOT}/tools:{DATA}/stock/py')
    controls = canonical(subprocess.check_output([sys.executable, '-B', '-m', 'splitx.forecast', '--gate', gate_pin,
                                                  '--track', track, '--stock'], cwd=ROOT, env=env))
    new = additions(frame, gate)
    require(controls['rows'].keys() == new, 'wrong stock frame')
    forecasts = dict(previous['forecasts']) if previous else {}
    require(forecasts.keys().isdisjoint(new), 'repricing an existing forecast')
    forecasts.update({row['id']: price(frame, row, gate['passed'][row['id']], controls['rows'][row['id']], graph, prior)
                      for row in frame['rows'] if row['id'] in new})
    require(forecasts.keys() == gate['passed'].keys(), 'missing forecast')
    result = dict(schema='polymorphic-tensile/splitx-freeze/1', panel=PANEL, plan_sha256=PLAN, gate_pin=gate_pin,
                track=track, timing_arch=TARGET[track], prior=gate.get('prior'), pending=gate['pending'],
                deadline_utc=DEADLINE, scheduler_rule='25 registered; paired UIDs only; late starts separate, no replacement',
                devices_sha256=sha(verified(OUT / 'devices-staged.json', model_pin)),
                gate_sha256=sha(encode(gate)), workspace_sha256=sha(verified(ARTIFACT, model_pin)),
                model_pin=model_pin, drivers=drivers, source=source, stock=controls['build'],
                native=runtime(extensions.NATIVE), constants_sha256=extensions.constants()[1],
                replay=history, admission=screen, methods=METHODS, primary='gfx942.overall.uid.all-minus-zero',
                flags={name: extensions.SWITCHES[name] for name in NATIVE},
                units='cycles and latency percent vs USO1 clamp; negative faster',
                cache='fixed buffers, warm on both targets', support=support(frame, gate),
                inference=dict(seed=5105, samples=10000, units=['uid', 'problem', 'text_sha256'],
                               strata=['overall', *STRATA], environments=['bare', 'scheduled'],
                               sensitivities=['floor<=5pp', 'text_sha256', 'environment'],
                               primary='95% paired percentile upper bound < 0, UID median absolute log-error gap',
                               support='complete common contrasts, no substitutions or fallback; no pooling of arches'),
                refused=gate['refused'], forecasts=forecasts)
    if previous:
        varying = {'gate_pin', 'gate_sha256', 'support', 'track', 'timing_arch', 'prior', 'pending', 'refused', 'forecasts'}
        for name in previous.keys() - varying:
            require(encode(result[name]) == encode(previous[name]), 'rule drift: ' + name)
    return result


def graph_edit(frame, freeze):
    rows = []
    for row in frame['rows']:
        case = row['id']
        estimate = freeze['forecasts'].get(case)
        rows.append({key: row[key] for key in ('id', 'arch', 'uid', 'index', 'stratum', 'problem', 'tiles', 'slots',
                                                'parts', 'edit')} | dict(K=row['cell']['K'],
                    predicted_delta_pct=estimate['delta_pct'] if estimate else None, measured_delta_pct=None,
                    refusal=freeze['refused'].get(case), pending=case in freeze['pending'], allocation_bytes=allocation(row)))
    base = folder(freeze['track']).relative_to(ROOT).as_posix()
    return graph_record('frozen' if freeze['track'] == 'L' else 'primary',
                        {base + '/freeze.json': sha(encode(freeze)), base + '/gate.json': freeze['gate_sha256']}, rows)


def run(args):
    frame = plan()
    with contextlib.redirect_stdout(sys.stderr):
        gate = assemble('gate', args.gate, track=args.track)
    if args.stock:
        sys.stdout.buffer.write(encode(stock(frame, gate)))
        return
    path = folder(args.track) / 'freeze.json'
    model_pin = git('rev-parse', 'HEAD') if args.write else canonical(path.read_bytes())['model_pin']
    if args.track == 'P':
        model_pin = canonical(verified(FREEZE, gate['prior']))['model_pin']
    result = document(frame, gate, args.gate, model_pin)
    publish(path, encode(result), args.write)
    publish(EDIT if args.track == 'L' else EDITS / 'codex-splitx-primary.json', encode(graph_edit(frame, result)), args.write)
    print(result['support'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gate', required=True)
    parser.add_argument('--track', choices=TARGET, default='L')
    output = parser.add_mutually_exclusive_group()
    output.add_argument('--stock', action='store_true', help=argparse.SUPPRESS)
    output.add_argument('--write', action='store_true')
    run(parser.parse_args())
