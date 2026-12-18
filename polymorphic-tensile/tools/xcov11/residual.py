#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m xcov11.residual [--build | --pack --through L9_GATE] [--write]."""

import argparse
from collections import Counter, defaultdict
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import yaml

from cover11 import census as base, inventory as typed, proof
from eval10 import strata
from ga3_10.roster import blob
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import inventory as library, schedule
from perfwave9.panel import compact, save
from xcov11 import admit, census, inventory, releases, texts, wire


X12 = '43385b99a053c0e9f1c13c03601c793737ab3251'
X14 = 'ae9af8aa09c9acdbb7a0697852bc5b7672e346ed'
E54 = '9fd0cea6d0c'
E52_CLOSURE = 'cf37f5fef587294bb791a959181ff1417cb79f57d349e9e99cef6e2f7dd8b6d8'


def sources():
    groups, additional = defaultdict(dict), {}
    for target in ('x3f', 'x3s'):
        for path, entry in releases.population()[target].items():
            if entry['refusal'] == 'separate_equality_matcher':
                suffix = Path(path).name.split('_', 4)[4]
                name = 'X3Eq' + sha(suffix.encode())[:10]
                require(entry['layout'] not in groups[name], 'duplicate Equality table')
                groups[name][entry['layout']] = dict(entry, class_name=target)
            elif entry['refusal']:
                require(target == 'x3f' and entry['refusal'] == 'additional_output', 'unexpected exclusion')
                additional[path] = entry
    require(sum(map(len, groups.values())) == 13 and len(additional) == 12, 'unaccounted residual table')
    return groups, additional


def output_limits(entries):
    data = {}
    for path, entry in entries.items():
        raw = (census.prior.BASE / path).read_bytes()
        require(sha(raw) == entry['source'] and entry['keys'] == entry['solutions'] == 1, 'wrong singleton')
        ((key, _),) = yaml.load(raw, Loader=yaml.CSafeLoader)['ExactLogic']
        rows, cols, batch, depth = key[:4]
        minimum = 4 * rows * cols * batch * 2
        data[path] = dict(source=entry['source'], problem=f'gfx942|{rows}|{cols}|{depth}|{batch}',
                          logical_minimum_bytes=minimum, exceeds_space=minimum > strata.SPACE,
                          unbound=[key for key in ('UseE', 'Gradient', 'OutputAmaxD') if entry['problem'][key]])
    return data


def reconcile(groups, files, additional):
    expected = {entry['path']: entry for group in groups.values() for entry in group.values()}
    require(files.keys() == expected.keys() and not files.keys() & additional.keys()
            and all(all(info[key] == expected[path][key] for key in ('source', 'solutions', 'keys'))
                    for path, info in files.items()), 'different Equality population')
    counts = census.totals(expected | additional)
    require((counts['files'], counts['solutions'], counts['exact_keys']) == (25, 244, 287), 'missing residual sources')
    return counts


def history(revision):
    """Rebuild E52, then union any later published pool plans, never observations."""
    require(re.fullmatch('[0-9a-f]{11,40}', revision), 'pin a public history')
    pin = git('rev-parse', revision + '^{commit}')
    git('merge-base', '--is-ancestor', E54, pin)
    git('merge-base', '--is-ancestor', pin, admit.PEER)
    receipt = parse(verified(census.OUT / 'l8-admission.json', X14))
    plan = blob(receipt['plan'], pin)
    require(sha(plan) == receipt['plan_sha256'], 'changed L8 plan')
    frame = parse(plan)
    blocked = admit.history(frame, receipt['registration'])
    admit.include(blocked, frame['rows'])
    kernels = admit.prior.old_tables(pin)
    mapping, _, _ = texts.families(map(texts.index, texts.tables(['x3f', 'x3s'])))
    require(sha(compact(mapping)) == parse(verified(census.OUT / 'x3s-texts.json', X12))['mapping_sha256'],
            'changed release text mapping')
    for extension in (*admit.prior.proof_set('L7'), 'x3f', 'x3s'):
        own = extension.startswith('x3')
        directory, index, version = ((census.OUT, inventory, X12) if own else
                                     (base.OUT, typed, admit.prior.GRAD_RELEASE))
        ledger = parse(verified(directory / (extension + '-exclusions.json'), version))
        for key, values in ledger['keys'].items():
            blocked[key].update(values)
        for job in index.tables(sorted(ledger['releases'])):
            table = ledger['releases'][job[0]]['tables'][job[2]]
            kernels.extend(admit.witness((own, job, table, []))[1])
    peer, pairs = admit.peer_table(frame['history'], blocked, {})
    kernels.extend(peer)
    for body, code in pairs.items():
        require(mapping.setdefault(body, code) == code, 'inconsistent X4t code')
    for tag, (source, _, count) in texts.PENDING.items():
        check = parse((census.OUT / (tag + '-peer.json')).read_bytes())
        raw = blob('graph/codex-tcov11/' + tag + '-plan.json', source)
        rows = parse(raw)['rows']
        require(check['revision'] == source and check['plan'] == sha(raw) and count == len(rows), 'peer drift')
        for row in rows:
            require(mapping.setdefault(row['body'], row['code']) == row['code'], 'peer code drift')
        admit.include(blocked, rows)
    admit.close(kernels, blocked, mapping)
    baseline = sha(compact({key: sorted(values) for key, values in blocked.items()}))
    require(baseline == E52_CLOSURE and len(kernels) == 154999, 'changed E52 aliases or exposure')
    names = git('ls-tree', '--name-only', pin + ':polymorphic-tensile/graph/eval11').splitlines()
    later = {}
    for name in names:
        if not re.fullmatch(r'l\d+-plan.json', name) or int(name[1:].split('-')[0]) <= 8:
            continue
        raw = blob('graph/eval11/' + name, pin)
        admit.include(blocked, parse(raw)['rows'])
        later[name] = sha(raw)
    return blocked, mapping, kernels, dict(evaluator=pin, e52=baseline, later=later, alias_entries=len(kernels))


def equality(job, group):
    from tcov11 import serial

    header, items, choices = serial.read(job, group)
    problem = library.read(job[1] / (job[2] + '.dat.zlib'))['solutions'][0]['problemType']
    full = problem['useBias'] == 1 and problem['useScaleAlphaVec'] and problem['activationType'] == 'Hipblaslt_all'
    header['unbound_float_epilogue'] = header['class_name'] == 'x3f' and not full
    if not header['unbound_float_epilogue']:
        inventory.types(problem, header['class_name'])
    for item in items.values():
        item['recipe']['epilogue'] = dict(bias=problem['useBias'], activation=problem['activationType'],
                                          bias_types=problem['biasDataTypeWhiteList'])
    return header, items, choices


def screen(header, items, choices, blocked, collect=None):
    reasons, available, bodies, problems = Counter(), [], set(), set()
    for shape, index, issue in choices:
        item = items[index]
        reason = issue or inventory.schedule(item, blocked)
        if not reason:
            reason, row = inventory.candidate(shape, item, blocked)
            if row is not None:
                if header['unbound_float_epilogue']:
                    reason = 'unbound_float_epilogue'
                elif row['swizzle'] and row['ga'] == 2 and not row['bias']:
                    reason = 'unbound_plain_post'
                else:
                    available.append((shape, index))
                    bodies.add(row['code'])
                    problems.add(row['problem'])
                    if collect is not None:
                        collect.append(row)
        reasons[reason] += 1
    require(sum(reasons.values()) == header['keys'] and reasons['eligible'] == len(available), 'incomplete screen')
    with patch.object(proof, 'inventory', inventory):
        bounded = sorted(row['ga'] for row, _ in proof.specimen(available, items, blocked))
    return dict(first_reason=reasons, possible=len(available), codes=len(bodies), problems=len(problems),
                bounded_modes=bounded)


def freeze_boundary(revision):
    held = census.OUT / 'held-l9.json'
    frozen = verified(held, admit.OWNER)
    path = str(held.relative_to(ROOT.parent))
    registry = parse(verified('orchestration/ledger/frozen.json', admit.OWNER))
    receipt = parse(verified(census.OUT / 'l9-admission.json', admit.OWNER))
    require(receipt['peer'] == git('rev-parse', revision + '^{commit}') and registry[path]['sha256'] == sha(frozen)
            and parse(frozen)['plan_sha256'] == receipt['plan_sha256'] and 'L11' in receipt['checks']['predecessors'],
            'require the published L9 forecast and its admission boundary')
    return sha(frozen)


def packet_check(header, items, rows):
    name, target = header['release'], header['class_name']
    require(header['family'] == 'Equality' and target in ('x3f', 'x3s') and rows and all(
        row['release'] == name and row['layout'] == header['layout'] for row in rows), 'wrong Equality release')
    entries = [dict(row, id='cpu-' + sha(compact([header['source'], row['uid'], row['problem']]))[:16]) for row in rows]
    frame = dict(rows=entries, releases={name: {}}, kernels={row['uid']: items[row['index']] for row in rows})
    with (patch.object(releases, 'extension', {name: target}.__getitem__),
          patch.multiple(proof, census=census, releases=releases, wire=wire)):
        raw = proof.cpu_pack(frame)
        text = raw.decode('ascii')
        packets = wire.bind(frame, text)
    helpers = schedule.helpers(frame, text, releases={name: releases.folder(name)})[name]
    launches = sum(len(item['launches']) for arms in packets.values() for item in arms.values())
    require(len(packets) == len(rows) and launches == len(raw.splitlines()), 'incomplete local packing')
    return dict(keys=len(rows), launches=launches, helpers=len(helpers), packet_sha256=sha(raw),
                binding=sha(compact(packets)), modes=Counter('GA' + str(row['ga']) for row in rows))


def bounds(rows):
    counts = {key: len({row[key] for row in rows}) for key in ('uid', 'symbol', 'body', 'code', 'problem')}
    return dict(keys=len(rows), distinct=counts, independent_at_most=min(counts.values()))


def audit(build, revision, pack=False):
    from tcov11 import census as peer, tables

    freeze = freeze_boundary(revision) if pack else None
    groups, additional = sources()
    loaded = []
    with patch.object(peer, 'DATA', census.DATA):
        for name, group in sorted(groups.items()):
            require(build or (census.DATA / name / 'device.sha256').exists(), 'run with --build first')
            tables.build(name, group, 2)
            loaded.extend(equality(job, group) for job in inventory.tables([name]))
            print('verified', name, len(group), flush=True)
    blocked, mapping, kernels, boundary = history(revision)
    for _, items, _ in loaded:
        kernels.extend(admit.prior.identities(items))
        for item in items.values():
            body, code = item['abi']['body'], item['abi']['code']
            require(mapping.setdefault(body, code) == code, 'conflicting Equality image')
    blocked['code'] = admit.close(kernels, blocked, mapping)
    boundary['after_equality'] = {key: len(values) for key, values in blocked.items()}
    boundary['closed'] = sha(compact({key: sorted(values) for key, values in blocked.items()}))
    files, survivors = {}, []
    for header, items, choices in loaded:
        before = screen(header, items, choices, defaultdict(set))
        rows = []
        after = screen(header, items, choices, blocked, rows if pack else None)
        require(after['possible'] <= before['possible'], 'exposure increased supply')
        files[header['path']] = dict(**header, before=before, after=after)
        if rows:
            files[header['path']]['host'] = packet_check(header, items, rows)
            survivors.extend(rows)
    counts = reconcile(groups, files, additional)
    if pack:
        require(len(survivors) == sum(item['after']['possible'] for item in files.values()), 'unpacked key')
        boundary.update(l9_forecast=freeze, local_packets=bounds(survivors))
    return dict(schema='xcov11/residual/1', counts=counts, history=boundary, equality=files,
                additional_output=output_limits(additional), space_limit=strata.SPACE, serializer=texts.EQUALITY,
                scope='Necessary conditions only. No exposed dispatch, price, new admission or panel selection.')


def run():
    parser = argparse.ArgumentParser(prog='xcov11.residual', description=__doc__)
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument('--build', action='store_true')
    operation.add_argument('--pack', action='store_true')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--through', default=E54)
    args = parser.parse_args()
    result = audit(args.build, args.through, args.pack)
    path = census.OUT / ('residual-' + result['history']['evaluator'][:11] + '.json')
    save(path, compact(result), args.write)
    print(path.name, sha(path.read_bytes()), result['history'])
    for name, item in result['equality'].items():
        print(name.split('/')[-1], item['before']['possible'], item['after'])


if __name__ == '__main__':
    require(Path('/dev/dxg').samefile('/dev/null'), 'run under cover11/cpu.sh')
    git('merge-base', '--is-ancestor', texts.EQUALITY, 'origin/pt/codex-tcov11')
    with TemporaryDirectory() as scratch:
        archive = subprocess.check_output(['git', 'archive', texts.EQUALITY, '--', 'tools/tcov11'], cwd=ROOT)
        subprocess.run(['tar', '-xf', '-'], cwd=scratch, input=archive, check=True)
        tools = str(Path(scratch) / 'tools')
        sys.path.insert(0, tools)
        from tcov11 import disk

        os.environ['PYTHONPATH'] = tools + os.pathsep + os.environ['PYTHONPATH']
        raise SystemExit(disk.guarded([sys.executable, '-B', '-c', 'from xcov11.residual import run; run()', *sys.argv[1:]]))
