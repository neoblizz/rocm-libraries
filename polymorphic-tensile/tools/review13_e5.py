#!/usr/bin/env python3
"""Usage: python3 -B tools/review13_e5.py [--previews DIR [--gate DIR [--evidence SHA]]] (read-only)."""

import argparse
from collections import Counter
import json
from math import prod
from pathlib import Path
import re
import zlib

import msgpack

import review13_e4 as e4
from review13_e2 import E1C, E2, PREREG, SESSION, blob, full_key, git, parse, pinned, require, sha
from review13_e3 import commands, digest, observation
from review13_e4 import PRIOR, PRODUCT, read

REVISION = '0a11034375b'
PROTOCOL = '2ef3b1f1171ecac16b92ae1f4ab826e5a61a56574267aaf4bc7949c2d0fa86cc'
FLIGHT = '0b253e1ebe6ad0090a5767e1734f94c0b35a26e53a11ab60bbc3a60e10d1fb2a'
HELPER = 'Kernels.so-000-gfx942.hsaco'


def panel():
    freeze = json.loads(blob('56fa9f74a38', 'graph/claude-steer-12/e1c-freeze.json'))
    roster = json.loads(pinned(E1C / 'bench.json', freeze['roster_sha256']))
    anchors = json.loads(pinned(E2 / 'e1b-freeze.json', freeze['freeze_sha256']))['rows']
    results = json.loads(blob('f449f43dc71', 'graph/claude-steer-12/e1c-result.json'))['evidence']
    e2 = json.loads(git('show', PREREG + ':' + SESSION + 'e2-freeze.json'))
    refused = json.loads(pinned(E2 / 'inputs/selection.json', e2['selection']))['refused']
    require(len(set(roster['order'])) == len(roster['order']) == len(anchors) == results['rows'] == 272,
            'different original population')
    decisions = Counter()
    wins = {}
    for index, identifier in enumerate(roster['order']):
        key = f'{index:03}'
        case = roster['cases'][identifier]
        pins = results['per_row'][key]
        record = json.loads(pinned(E1C / 'run/records' / (key + '.json'), pins['record_sha256']))
        require(index == case['index'] == record['index'] and record['edit_id'] == identifier and
                case['argv'] == record['argv'] and case['stage_digests'] == record['stage_digests'], 'case drift')
        times = []
        for slot, arm in enumerate('ST' * 5):
            raw = pinned(E1C / 'run/slots' / key / f'{slot}-{arm}.log', pins['logs_sha256'][slot])
            times.append(parse(raw, case['argv'][slot], case['solution_uid'], case['stage_digests'][arm]))
        stats = observation(times)
        require(record['noise_floor_pct'] == 0 and record['s_median_us'] == stats['s_median_us'] and
                record['t_median_us'] == stats['t_median_us'] and
                record['decision'] == ('win' if stats['ln_ratio'] < 0 else 'loss'), 'E1c sign or median drift')
        decisions[stats['decision']] += 1
        command = case['argv'][1]
        if stats['decision'] != 'win' or not command[command.index('--d_type') + 1].endswith('_fnuz_r'):
            continue
        witness = anchors[index]['witness']
        shapes = {}
        for arm in 'ST':
            stages = witness[arm]['stages']
            require([stage['symbol'] for stage in stages] == case['stage_digests'][arm], 'wrong stages')
            shapes[arm] = [list(map(int, stage['launch'].split())) for stage in stages]
        target = int(command[command.index('--splitk') + 1])
        require((len(shapes['S']), len(shapes['T']), target) == ((1, 2, 2) if index == 87 else (2, 1, 1)),
                'unexpected addition or stage count')
        wins[index] = case, shapes, stats
    require(decisions['win'] == 113 and len(wins) == len(refused) == 81 and wins.keys() == set(refused),
            'E2 refused differs from FNUZ win set')
    del wins[87]
    order = sorted(wins, key=lambda index: sha(f'E5:13005:{index}'.encode('ascii')))
    require(order[:4] == [252, 138, 141, 146] and len(order) == 80, 'changed hash order')
    print('E1c', dict(decisions), 'FNUZ wins', len(refused), 'over 112', sum(index > 112 for index in refused),
          'removals', len(order), 'order sha256', sha(str(order).encode('ascii')))
    return {index: wins[index] for index in order[:4]}


def binding(case, shapes, report):
    command = case['argv'][0]
    columns = next(iter(read(PRIOR / 'bench.json')['cases'].values()))['key']
    key = full_key(command, columns)
    loaded = int(command[command.index('--solution_index') + 1])
    require(commands(key, loaded) == case['argv'] and key['batch_count'] == 1 and
            key['a_type'] == key['b_type'] and key['c_type'] == key['d_type'] and
            key['d_type'] in ('bf8_fnuz_r', 'f8_fnuz_r') and key['bias_vector'] == 1 and
            all(key['scale' + name] == 1 for name in 'ABCD'), 'wrong FNUZ key')
    elements = key['m'] * key['n']
    require(elements > 2048 and key['m'] % 4 == 0 and
            shapes['S'][1] == [256 * ((elements + 1023) // 1024), 1, 1, 256, 1, 1, 0, 0], 'PostGSU geometry')
    helper_type = 'B8N' if key['d_type'] == 'bf8_fnuz_r' else 'F8N'
    helper = f'Cijk_S{helper_type}_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU2_VW4'
    listing = (E1C / 'run/slots' / str(case['index']) / '0-S.log').read_text()
    names = dict(re.findall(r'^\s*--(Solution name|kernel name):\s*(.+?)\s*$', listing, re.M))
    main, other = [name.strip() for name in names['kernel name'].split(';')]
    require(other == helper and case['stage_digests'] ==
            dict(S=[sha(main.encode()), sha(helper.encode())], T=[sha(main.encode())]), 'stage order')
    edit, = [item['edit'] for item in report['candidates'] if item['edit']['id'] == report['ranking'][0]]
    require(report['source']['tensilelite_git'] == PRODUCT and not report['source']['tensilelite_dirty'] and
            report['source']['edit_id_scheme'] == 'logic-row-v1' and edit['solution_id'] == case['solution_uid'] and
            edit['param'] == 'GlobalSplitU' and (edit['from'], edit['to']) == (2, 1) and
            edit['derived_changes'] == {'AutoGSU': [-1, 2], 'WorkspaceCheck': [[4, 0, 2], [4, 0, 1]]} and
            edit['problem'] == dict(m=key['m'], n=key['n'], k=key['k'], batch=1), 'rank-1 removal')
    return dict(case, key=key, solution_name=names['Solution name'], kernel_name=main, solution_index=loaded,
                edit=edit, source=report['source'])


def installed(root, row, restriction, flight, previous, shapes):
    identity = row['identity']
    release = 'x1/' + identity['release']
    inventory = flight['installation']
    objects = inventory['objects'][release]
    modules = {identity['main']: identity['image'], HELPER: identity['helpers'][HELPER]}
    original = {name: checksum for name, checksum in objects.items() if not name.endswith('.dat.zlib')}
    require(identity['wire'] == 'x1' and original == previous['objects'][release] and len(objects) == 12 and
            all(objects[name] == checksum for name, checksum in modules.items()), 'different release')
    name = identity['main'][:-3] + '.dat.zlib'
    table = pinned(root / 'data' / name, objects[name])
    solutions = msgpack.unpackb(zlib.decompress(table), strict_map_key=False)['solutions']
    loaded, uid = row['solution_index'], e4.uid_number(row)
    solution, = [item for item in solutions if item['index'] == loaded or item['solutionUid'] == uid]
    aliases = sorted(item['index'] for item in solutions if item['kernelName'] == row['kernel_name'])
    mapping = solution['sizeMapping']
    require(solution['index'] == loaded and solution['solutionUid'] == uid and solution['name'] == row['solution_name']
            and solution['kernelName'] == row['kernel_name'] and solution['libraryLogicIndex'] == restriction['slot']
            and aliases == ([3216, 3218, 3219] if row['index'] == 146 else [loaded])
            and solution['internalArgsSupport']['gsu'] is True and mapping['globalSplitU'] == -1
            and mapping['globalAccumulation'] == 2 and mapping['globalSplitUPGR'] >= 2
            and prod(mapping['workGroup']) == restriction['threads'] == 256
            and mapping['macroTile'][:2] == restriction['macro_tile'], 'different split or table identity')
    expected = dict(index=loaded, uid=uid, solution=solution['name'], table=sha(table), modules=modules,
                    symbol_indices=aliases, release=identity['release'])
    require(inventory['bindings'][str(row['index'])] == expected, 'unbound module')
    output = 'B8N' if row['key']['d_type'] == 'bf8_fnuz_r' else 'F8N'
    row.update(threads=256, macro_tile=mapping['macroTile'][:2], shapes=shapes, installed=expected,
               helper=f'Cijk_S{output}_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU2_VW4')
    require(all(e4.dispatch(row, arm) == shapes[arm][0] for arm in 'ST'), 'unexpected main grid')


def stub(proof, case, home, call, manifest, handoff):
    folder = proof / 'stub'
    remote = home / 'pt-data/codex-p13-cli/e5'
    target = remote / 'proof' / proof.name / 'stub'
    old = remote / 'run' / proof.name
    argv = [arg.replace(str(old) + '/', str(target) + '/') for arg in call['argv']]
    argv[argv.index('--bench') + 1] = '/usr/bin/false'
    env = dict(call['environment'], E4_LOGDIR=str(target / 'logs'), E4_BENCH='/usr/bin/false')
    del env['PT_GPU']
    env.update(dict.fromkeys(e4.MASK, '-1'))
    report = read(folder / 'report.json')
    record, = report['verification']
    child = json.loads(pinned(folder / 'logs/0.json', handoff))
    require(read(folder / 'command.json') == dict(argv=argv, environment=env) and
            read(folder / 'bench.json') == manifest and read(folder / 'exit.json') == {'code': 4} and
            child == dict(argv=['/usr/bin/false', *case['argv'][0][1:]], environment=env, code=1, sha256=sha(b'')) and
            record['decision'] == 'error' and record['argv'] == case['argv'][:1] and len(list((folder / 'logs').glob('*.log'))) == 1
            and not report['emitted'] and not (folder / 'cache.csv').exists(), 'wrong masked CLI handoff')


def preflight(root, previews):
    protocol = json.loads(pinned(root / 'protocol.json', PROTOCOL))
    flight = json.loads(pinned(root / 'preflight.json', FLIGHT))
    data = root / 'data'
    prior = json.loads(pinned(data / 'e1c-preflight.json', '45dd0e50317a9bac5617223566f65ae39fa4694e5c3438001888fdaef9c80d0e'))
    parent = json.loads(pinned(data / 'e3-protocol.json', e4.BASE))
    require(protocol['preflight_sha256'] == FLIGHT and protocol['product'] == PRODUCT and protocol['tools'] == e4.TOOLS
            and protocol['indices'] == list(previews) and protocol['controls'] == e4.CONTROLS
            and protocol['descriptive'] == e4.TIMES and protocol['cutoff_ns'] == 1800 * 10**9 and
            protocol['preregistration_sha256'] == sha(blob('d2bc92cfd1d', 'orchestration/specs/e5-prereg.md')) ==
            sha((data / 'e5-prereg.md').read_bytes()), 'not preregistered E5')
    require(set(flight['evidence']) == {'bin', 'runtime', 'deps', 'data', 'proof'}, 'missing group')
    for group, inventory in flight['evidence'].items():
        directory = root / group
        require(inventory == {str(path.relative_to(directory)): sha(path.read_bytes()) for path in directory.rglob('*')
                              if path.is_file() and not path.is_symlink()}, 'changed files: ' + group)
    previous = prior['library_manifest']
    installation = flight['installation']
    require(protocol['inventory_sha256'] == digest(dict(installation=installation, loader=flight['loader'])) and
            prior['library_manifest_sha256'] == digest(previous) and len(installation['objects']) == 3 and
            all(previous['binaries'][name] == checksum for name, checksum in installation['host']['original'].items())
            and prior['devices'] == [device['provenance'] for device in parent['devices']] and
            protocol['devices'] == [dict(old, provenance=dict(old['provenance'], git_sha=PRODUCT))
                                    for old in parent['devices']], 'host or device mismatch')
    for name, field in [('e3-device', 'query'), ('capture.so', 'capture'), ('ptpool.sh', 'ptpool'),
                        ('e1_trace.cpp', 'trace_source')]:
        require(flight['evidence']['bin'][name] == parent[field + '_sha256'], 'different helper: ' + name)
    e4.loaders(root, flight, keys=previews, e5=True)
    cases = {}
    home = Path(flight['home'])
    for index, candidate in zip(previews, read(data / 'inputs.json'), strict=True):
        key = str(index)
        case, shapes, local = previews[index]
        proof = root / 'proof' / key
        ranks = flight['ranks'][key]
        dry = json.loads(pinned(proof / 'dry.json', ranks['dry']))
        source = dict(local['source'], logic_file=SESSION + f'build/e5/{index}.yaml')
        restriction = candidate.pop('restriction')
        require(candidate == {name: value for name, value in case.items() if name not in ('source', 'edit')} and
                dry['source'] == source and dry['candidates'] == local['candidates'] and dry['ranking'] == local['ranking']
                and dry['ranking'][0] == ranks['first'] == case['edit']['id'] and len(dry['previews']) == 1 and
                not dry['emitted'] and not dry['verification'], 'different preview or input')
        case['source'] = source
        installed(root, case, restriction, flight, previous, shapes)
        plan = ranks['plan']
        cases[index] = case, plan
        logs = proof / 'logs'
        e4.rank(json.loads(pinned(logs / 'rank.json', ranks['rank'])), case, plan)
        require(plan == dry['inputs']['plan'] == sha((logs / 'plan.json').read_bytes()) ==
                sha((data / f'{key}.plan.json').read_bytes()) and
                ranks['scores'] == dry['inputs']['scores'] == sha((logs / 'scores.json').read_bytes()), 'rank drift')
        for lane, (device, command) in enumerate(zip(protocol['devices'], protocol['commands'][key], strict=True)):
            fields = {name: case[name] for name in ('key', 'solution_uid', 'solution_index', 'kernel_name', 'solution_name')}
            manifest = dict(schema='optgraph.bench/1', plan_sha256=plan, provenance=device['provenance'],
                            library_manifest_sha256=protocol['inventory_sha256'], cases={ranks['first']: fields})
            calls = e4.schedule(home, case, plan, lane, e5=True)
            require(digest(manifest) == command['manifest_sha256'] and digest(calls) == command['schedule_sha256'],
                    'different schedule or manifest')
            if lane == 0:
                stub(proof, case, home, calls['run'], manifest, flight['handoffs'][key])
    e4.sources(flight, cases, REVISION, e5=True)
    print('E5 gate', REVISION, 'files', sum(map(len, flight['evidence'].values())), 'contexts', len(flight['loader']),
          'schedules', len(cases) * len(protocol['devices']), 'stubs', len(flight['handoffs']))
    return cases, protocol, flight


def trace(folder, case, mode, result, home):
    identity = case['identity']
    directory = home / 'pt-data' / e4.ROOTS[identity['wire']] / 'inputs' / identity['release']
    arm = e4.CONTROLS.get(mode, mode)
    stages = [(identity['main'], case['kernel_name'])]
    if arm == 'S':
        stages.append((HELPER, case['helper']))
    lines = (folder / (mode + '.trace')).read_text().splitlines()
    require(result['code'] == 76 and len(lines) == len(stages), 'wrong dispatch count or exit: ' + mode)
    observed = []
    for line, (image, name), grid in zip(lines, stages, case['shapes'][arm], strict=True):
        module, symbol, geometry, arguments, scratch = line.split('\t')
        require(module == str(directory / image) and symbol == name and list(map(int, geometry.split())) == grid
                and re.fullmatch(r'(?:[0-9a-f]{2}){1,4096}', arguments) and 0 <= int(scratch) < 2**64,
                'wrong module, symbol, geometry or arguments: ' + mode)
        observed.append(dict(module=module, symbol=symbol, grid=grid))
    witness = read(folder / 'witness.json')
    info = case['installed']
    require(witness['stages'][arm] == observed and witness['split'] == 2 and
            witness['image'] == identity['image'] and witness['helpers'] == identity['helpers'] and
            all(witness[key] == info[key] for key in ('table', 'index', 'release', 'uid', 'symbol_indices')),
            'fresh witness binding')
    if mode in ('S', 'T'):
        calls = [line for line in (folder / (mode + '.err')).read_text().splitlines() if line.startswith('E5_INIT')]
        expected = f"E5_INIT\t{info['index']}\t{info['uid']}\t0"
        require(calls and calls == [expected] * witness['initialize'][arm], 'ambiguous initialization')


def reconcile(root, outcomes, begin, end):
    run = root / 'run'
    terminal = read(run / 'terminal.json')
    wins = sum(stats['decision'] == 'win' for stats, _ in outcomes.values())
    require(terminal['protocol'] == PROTOCOL and terminal['lane'] == 0 and terminal['reason'] is None and
            terminal['journal_sha256'] == sha((run / 'journal.json').read_bytes()) and
            terminal['start_ns'] == begin and terminal['end_ns'] == end and terminal['exclusive_ns'] == end - begin
            and terminal['integrity_all_four'] and terminal['verified'] == 4 and
            terminal['controls_complete'] == terminal['emitted'] == wins, 'terminal totals')
    for (index, (stats, times)), item in zip(outcomes.items(), terminal['outcomes'], strict=True):
        win = stats['decision'] == 'win'
        expected = dict(index=index, planned=2, split=2, integrity=True, status='verified', slots=10,
                        decision=stats['decision'], emitted=int(win), disk=win, controls=e4.CONTROLS if win else {},
                        s_us=stats['s_median_us'], t_us=stats['t_median_us'], ln_ratio=stats['ln_ratio'],
                        times_us=times, detail=None, errors={})
        if win:
            expected['median_us'] = stats['descriptive_us']
        require(expected == item, 'terminal mismatch: ' + str(index))
    print('reconciled', digest(terminal), 'journal', terminal['journal_sha256'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previews', type=Path)
    parser.add_argument('--gate', type=Path)
    parser.add_argument('--evidence', help='sealed manifest SHA-256; --gate must point at the evidence directory')
    args = parser.parse_args()
    if args.gate and not args.previews:
        parser.error('--gate requires --previews')
    if args.evidence and not args.gate:
        parser.error('--evidence requires --gate')
    previews = {}
    for index, (case, shapes, stats) in panel().items():
        command = case['argv'][1]
        require(shapes['S'][0][0] == 2 * shapes['T'][0][0] and shapes['S'][0][1:] == shapes['T'][0][1:]
                and case['stage_digests']['T'] == case['stage_digests']['S'][:1], 'main mismatch')
        print(index, 'installed', command[command.index('--solution_index') + 1],
              'S/main S/helper T/main global X', *(grid[0] for grid in shapes['S'] + shapes['T']),
              'prior S/T us', stats['s_median_us'], stats['t_median_us'])
        if args.previews:
            raw = (args.previews / f'{index}.13.json').read_bytes()
            report = json.loads(raw)
            require(raw == (args.previews / f'{index}.37.json').read_bytes() and len(report['previews']) == 1 and
                    not report['emitted'] and not report['verification'], 'dry run drift')
            row = binding(case, shapes, report)
            previews[index] = row, shapes, report
            print('logic', row['source']['logic_sha256'][:12], 'first', row['edit']['id'][:12])
    if args.gate:
        cases, protocol, flight = preflight(args.gate, previews)
        if args.evidence:
            observed = e4.replay(args.gate, args.evidence, 0, PROTOCOL, protocol, flight, cases, e5_trace=trace)
            reconcile(args.gate, *observed)
