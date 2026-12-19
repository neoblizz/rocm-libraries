#!/usr/bin/env python3
"""Usage: python3 -B polymorphic-tensile/tools/review13_e4.py --previews DIR [--flight DIR PIN COMMIT].

Independent checks for the four exposed E4 keys. No CLI or runner imports.
"""

import argparse
import io
import json
from pathlib import Path
import tarfile

from review13_apply import checksum
from review13_e3 import blob, check_protocol, digest, git, grid, observation, parse, pinned, require, sha
from review13_e3r import BASE


PRODUCT = '32a5273a57dfda4d5f5e42f76e9a8b9afa03a5ab'
TOOLS = '094ce0ee5a736859e0a5bf13235591874e2e4f9c'
KEYS = (21, 184, 234, 292)
PRIOR = Path.home() / 'pt-data/codex-p13-cli/e3/attempt2/evidence/bundle'
CONTROLS = dict(original='S', patched='S', off='S', cell='S', foreign='S', apply='T')
TIMES = [f'time{sample}' for sample in range(5)]
MASK = ('HIP_VISIBLE_DEVICES', 'ROCR_VISIBLE_DEVICES', 'CUDA_VISIBLE_DEVICES')


def uid_number(case):
    number = 0
    for digit in case['solution_uid'][2:]:
        number = number * 62 + '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'.index(digit)
    return number


def selected():
    panel, bench, _ = check_protocol(PRIOR, BASE)
    rows = {}
    for index, loaded, split in zip(KEYS, (334, 15943, 76, 6144), (3, 2, 2, 2), strict=True):
        identifier = bench['order'][index]
        case = bench['cases'][identifier]
        edit = case['edit']
        require(edit['id'] == panel[index]['edit_id'] == identifier and
                case['solution_index'] == loaded and case['solution_uid'] == edit['solution_id'] and
                edit['param'] == 'GlobalSplitU' and edit['from'] == split and edit['to'] == 1 and
                'AutoGSU' in edit['derived_changes'] and case['source']['tensilelite_git'] == PRODUCT and
                case['stage_digests']['S'] == case['stage_digests']['T'] == [sha(case['kernel_name'].encode())],
                'different exposed edit')
        rows[index] = case, panel[index]['plan_sha256']
    return rows


def rank(report, case, plan):
    require(report['inputs']['plan'] == plan and report['source'] == case['source'] and
            report['ranking'][0] == case['edit']['id'] and not report['include_additions'], 'rank or input drift')
    candidate, = [item for item in report['candidates'] if item['edit']['id'] == report['ranking'][0]]
    require(candidate['edit'] == case['edit'], 'different rank-1 payload')


def dispatch(case, arm):
    require(arm in ('S', 'T'), 'unknown arm')
    count = grid(case) * (case['edit']['from'] if arm == 'S' else 1)
    return [count, 1, 1, case['threads'], 1, 1, 0, 0]


def verified(case, record, logs):
    require(record['verifier'] == 'bench' and record['repeats'] == 5 and record['bitwise_ok'] is None and
            record['noise_floor_pct'] == 1 and record['edit_id'] == case['edit']['id'] and
            record['argv'] == case['argv'] and record['provenance']['git_sha'] == PRODUCT and
            all(record[name] == case[name] for name in ('key', 'solution_index', 'solution_uid',
                                                       'solution_name', 'kernel_name')), 'verification binding')
    bias_off = None if case['key']['bias_vector'] else 'bf16_r'
    times = [parse(raw, command, case['solution_uid'], case['stage_digests'][arm], bias_off_type=bias_off)
             for raw, command, arm in zip(logs, case['argv'], 'ST' * 5, strict=True)]
    result = observation(times)
    require(times == [pair[arm] for pair in record['pairs_us'] for arm in 'ST'] and
            all(record[name] == value for name, value in result.items()), 'wrong timing or decision')
    return result


def expected_row(record):
    fields = ('solution_index', 'kernel_name', 'solution_name', 'verifier', 's_median_us',
              't_median_us', 'noise_floor_pct', 'dispersion_log', 'bitwise_ok')
    row = dict(schema_version=1, git_version=PRODUCT, **record['key'], required_workspace=256 << 20,
               us=record['t_median_us'], overlay_schema=1, solution_uid=uid_number(record), gsu=1, wgm=None,
               verify_sha256=digest(record), **record['provenance'], **{name: record[name] for name in fields})
    cells = {name: '' if value is None else str(value) for name, value in row.items()}
    cells['bitwise_ok'] = 'null'
    row['overlay_checksum'] = cells['overlay_checksum'] = checksum(cells)
    return row, cells


def delivery(record, emitted, cache):
    """Check both directions even when there are no emitted rows to exercise."""
    if record['decision'] != 'win':
        require(not emitted and cache is None, 'unexpected delivery')
        return
    expected, cells = expected_row(record)
    require(digest(emitted) == digest([expected]) and cache is not None, 'lost win or wrong emitted record')
    header, body = cache.decode().splitlines()
    names = header.strip().split(',')
    require(len(names) == len(cells) and dict(zip(names, body.split(','), strict=True)) == cells,
            'wrong on-disk overlay')


def sources(flight, cases, commit):
    paths = ('projects/hipblaslt/utilities/optgraph', 'projects/hipblaslt/tensilelite/tensilelite')
    with tarfile.open(fileobj=io.BytesIO(git('archive', PRODUCT, *paths))) as archive:
        expected = {entry.name: sha(archive.extractfile(entry).read()) for entry in archive
                    if entry.isfile() and entry.name.endswith('.py')}
    for case, _ in cases.values():
        expected[case['source']['logic_file']] = case['source']['logic_sha256']
    require(flight['sources']['python'] == expected, 'different stock planner or verifier')
    changed = git('diff', '--name-only', '04ea93860a3', PRODUCT, '--', 'projects/hipblaslt/library')
    patched = flight['sources']['patched']
    require(not changed and len(patched) == 6 and all(
        checksum == sha(git('show', PRODUCT + ':' + name)) for name, checksum in patched.items()),
        'different host sources')
    runtime = flight['evidence']['runtime']
    for name, expected_hash in runtime.items():
        require(expected_hash == sha(blob(commit, 'sessions/codex-p13-cli/' + name)), 'changed runtime: ' + name)
    require({'e4_apply.cpp', 'e4_freeze.py', 'e4_protocol.py', 'e4_observer/sitecustomize.py'} <= runtime.keys(),
            'missing consumer or observer')


def loaders(root, flight):
    base = {'bash', 'device', 'env', 'flock', 'git', 'mkdir', 'origami', 'python3', 'rocisa', 'sleep'}
    contexts = ('S', 'bench', 'original', 'patched', 'time0')
    require(flight['loader'].keys() == base | {f'{index}-{mode}' for index in KEYS for mode in contexts},
            'loader coverage')
    binaries = flight['evidence']['bin']
    host = flight['installation']['host']
    for label, evidence in flight['loader'].items():
        result = pinned((root / 'proof/loader' / (label + '.json')).read_bytes(), evidence['proof'])
        env, mapped = result['environment'], evidence['mapped']
        require(result['code'] == 0 and not result['stderr'] and all(env[key] == '-1' for key in MASK)
                and not any(error in result['stdout'] for error in ('not found', 'undefined symbol', 'error:')),
                'loader error: ' + label)
        if 'LD_PRELOAD' in env:
            require(env['LD_TRACE_LOADED_OBJECTS'] == '1' and env['LD_BIND_NOW'] == env['LD_WARN'] == 'yes',
                    'incomplete relocation trace')
        else:
            require(result['command'][1] == '-r', 'missing relocation check')
        if label in ('rocisa', 'origami'):
            module = Path(env['LD_PRELOAD']).name
            require(mapped[module] == flight['evidence']['deps'][('rocisa/' if label == 'rocisa' else '') + module]
                    and not any(name.startswith(('libamdhip', 'libhsa-')) for name in mapped), 'adapter linkage')
        if label not in base:
            mode = label.split('-')[1]
            libraries = host['original' if mode == 'original' else 'patched']
            capture = binaries['capture.so'] if mode in ('S', 'original', 'patched') else None
            target = host['bench'] if mode in ('S', 'bench') else binaries['e4-apply']
            require(evidence['target'] == target and mapped.get('capture.so') == capture and
                    all(mapped[name + '.1'] == checksum for name, checksum in libraries.items()),
                    'loader binding: ' + label)


def preflight(root, pin, commit, cases, directory):
    protocol = pinned((root / 'protocol.json').read_bytes(), pin)
    flight = pinned((root / 'preflight.json').read_bytes(), protocol['preflight_sha256'])
    parent = pinned((root / 'data/e3-protocol.json').read_bytes(), BASE)
    require(protocol['product'] == PRODUCT and protocol['tools'] == TOOLS and protocol['indices'] == list(KEYS)
            and protocol['controls'] == CONTROLS and protocol['descriptive'] == TIMES
            and protocol['cutoff_ns'] == 1800 * 10**9 and protocol['preregistration_sha256'] ==
            sha(blob('468f33e1c78', 'orchestration/specs/e4-prereg.md')) == sha((root / 'data/e4-prereg.md').read_bytes()),
            'different E4-A1')
    require(set(flight['evidence']) == {'bin', 'runtime', 'deps', 'data', 'proof'}, 'missing evidence group')
    for group, inventory in flight['evidence'].items():
        folder = root / group
        require(inventory == {str(path.relative_to(folder)): sha(path.read_bytes()) for path in folder.rglob('*')
                              if path.is_file() and not path.is_symlink()}, 'changed evidence: ' + group)
    sources(flight, cases, commit)
    loaders(root, flight)
    installed = flight['installation']
    require(protocol['inventory_sha256'] == digest(dict(installation=installed, loader=flight['loader'])) and
            all(parent['library_manifest']['binaries'][name] == checksum
                for name, checksum in installed['host']['original'].items()), 'changed original host')
    require(protocol['devices'] == [dict(old, provenance=dict(old['provenance'], git_sha=PRODUCT))
                                    for old in parent['devices']], 'device drift')
    for name, field in [('e3-device', 'query'), ('capture.so', 'capture'), ('ptpool.sh', 'ptpool'),
                        ('e1_trace.cpp', 'trace_source')]:
        require(flight['evidence']['bin'][name] == parent[field + '_sha256'], 'different helper: ' + name)
    for index, (case, plan) in cases.items():
        key = str(index)
        identity = case['identity']
        release = 'e3/' + identity['release']
        require(installed['objects'][release] == parent['library_manifest']['objects'][release] and
                installed['bindings'][key] == dict(index=case['solution_index'], uid=uid_number(case),
                                                    module=identity['image'], table=identity['table'],
                                                    symbol=sha(case['kernel_name'].encode())), 'module identity')
        proof = root / 'proof' / key
        logs = proof / 'logs'
        dry = (proof / 'dry.json').read_bytes()
        require(dry == (directory / f'{index:03}.13.json').read_bytes(), 'different preview')
        ranks = flight['ranks'][key]
        rank(pinned((logs / 'rank.json').read_bytes(), ranks['rank']), case, plan)
        require(ranks['first'] == case['edit']['id'] and ranks['dry'] == sha(dry) and
                ranks['plan'] == plan == sha((logs / 'plan.json').read_bytes()) and
                ranks['scores'] == json.loads(dry)['inputs']['scores'] == sha((logs / 'scores.json').read_bytes()),
                'observer drift')
        for device, command in zip(protocol['devices'], protocol['commands'][key], strict=True):
            binding = {name: case[name] for name in ('key', 'solution_uid', 'solution_index',
                                                     'kernel_name', 'solution_name')}
            manifest = dict(schema='optgraph.bench/1', plan_sha256=plan, provenance=device['provenance'],
                            library_manifest_sha256=protocol['inventory_sha256'], cases={ranks['first']: binding})
            require(digest(manifest) == command['manifest_sha256'], 'manifest drift')
    print('Preflight', protocol['preflight_sha256'], 'files', sum(map(len, flight['evidence'].values())),
          'contexts', len(flight['loader']), 'manifests', len(cases) * len(protocol['devices']))
    return protocol, flight


def previews(directory, cases):
    for index, (case, plan) in cases.items():
        raw = (directory / f'{index:03}.13.json').read_bytes()
        require(raw == (directory / f'{index:03}.37.json').read_bytes(), 'seed drift')
        report = json.loads(raw)
        rank(report, case, plan)
        require(not report['verification'] and not report['emitted'] and len(report['previews']) == 1 and
                report['previews'][0]['edit_id'] == case['edit']['id'], 'not a single preview')
        print(index, 'rank-1 removal, preview only', sha(raw), 'expected X',
              [dispatch(case, arm)[0] for arm in 'ST'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previews', type=Path, required=True)
    parser.add_argument('--flight', nargs=3, metavar=('DIR', 'PIN', 'COMMIT'))
    args = parser.parse_args()
    cases = selected()
    previews(args.previews, cases)
    if args.flight:
        root, pin, commit = args.flight
        preflight(Path(root), pin, commit, cases, args.previews)
