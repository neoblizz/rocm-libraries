"""Usage: in the E41 export under cpu.sh: ABS_PATH/d21_register.py PANEL catalog|gate|aa|st [--check]."""

import argparse
import json
from pathlib import Path

import d21
from d21_stage import PINS, pinned
from receipts import DATA, ROOT, checked_job, git, parse, read, require, sha


EXPORT = DATA / 'snap3'
PIN = PINS['eval11']
STEPS = ('gate', 'aa', 'st')
FLOOR = ('Eight lowest SHA256(D21: + ID) within each original partition shard. Copy S as T, both passes. '
         'Nearest-rank p90 of absolute event log ratios by node, then max(node, device p90) per device. '
         'Additional resolution veto only, not primary filtering; repeat must also clear it if small.')


def kit(panel):
    from eval10 import gate, report
    from eval11 import audit, score
    from perfwave9 import trace, worker

    git('merge-base', '--is-ancestor', PIN, 'origin/pt/codex-eval11')
    for module in (gate, report, audit, score, trace, worker):
        path = Path(module.__file__)
        name = path.relative_to(EXPORT / 'eval11/polymorphic-tensile').as_posix()
        require(pinned(EXPORT, 'eval11', name) == path.read_bytes(), 'use E41 reader')
    stem = 'graph/eval11/' + panel.lower() + '-'
    entries = {suffix: pinned(EXPORT, 'eval11', stem + suffix) for suffix in
               ('jobs.json', 'plan.json', 'kernels.json', 'packets.tsv', 'gate.json', 'release.json', 'reveal.json')}
    digests = {key: sha(value) for key, value in entries.items()}
    frame, data, release, reveal = (parse(entries[key + '.json']) for key in ('plan', 'jobs', 'release', 'reveal'))
    registry = parse(pinned(EXPORT, 'eval11', 'orchestration/ledger/frozen.json'))
    require(panel in reveal['all_registered'] and frame['cohort'] == release['panel'] == panel
            and release['primary'] == frame['primary'] and frame['edit'] == 'gsu_strict'
            and registry['polymorphic-tensile/' + stem + 'release.json']['sha256'] == digests['release.json']
            and frame['kernels_sha256'] == digests['kernels.json']
            and release['plan_sha256'] == data['plan_sha256'] == digests['plan.json']
            and release['packets_sha256'] == data['build']['packets_sha256'] == digests['packets.tsv']
            and sorted(release['replicate']) == data['replicate'] == frame['replicate']
            and {row['id'] for row in frame['rows']} == data['jobs'].keys() == release['rows'].keys()
            and (data['blocks'], data['warm'], data['hot']) == (8, 4, 48), 'wrong panel or release')
    peers = {}
    for owner, source in release['peers'].items():
        revision, path = source['revision'], source['path']
        git('merge-base', '--is-ancestor', revision, source['branch'])
        seals = parse(git('show', revision + ':polymorphic-tensile/orchestration/ledger/frozen.json'))
        require(sha(git('show', revision + ':' + path)) == source['sha256'] == seals[path]['sha256'], 'forecast drift')
        peers[owner] = {key: source[key] for key in ('revision', 'path', 'sha256')}
    return frame, data, release, dict(pin=PIN, files=digests, forecasts=peers, primary=frame['primary'],
                                      bodies=len(data['jobs']), repeats=len(data['replicate']))


def catalog(panel, data, source, gpus):
    from perfwave9 import trace

    aa = d21.controls(data, gpus)
    for key, original in data['jobs'].items():
        command = original['command']
        case, arms, pairs = trace.decode(command)
        name, cloned, contrasts = trace.decode(d21.clone(command))
        reference, separate = arms['S'], cloned['T']
        require(case == name == key and pairs == contrasts == ['ST'] and cloned['S'] == reference
                and reference[0][1:] == separate[0][1:] and reference[1] == separate[1]
                and reference[3] == separate[3] == 3 and
                [launch.replace('PACK S ', 'PACK T ') for launch in reference[2]] == separate[2], 'bad A/A packet')
    sets = dict(aa=aa, st=data)
    schedules = {action: {key: d21.schedule(sets[key], gpus, action != 'gate')
                          for key in (sets if action == 'gate' else [action])} for action in STEPS}
    return dict(schema='burst11/d21/1', panel=panel, source=source, schedule=schedules, deadline='2026-12-18T05:00:00-08:00',
                controls={key: entry['forced_gpu'] for key, entry in aa['jobs'].items()}, aa_rule=FLOOR,
                completion='Score only if all registered rows and repeats complete on one bound node. '
                           'Otherwise descriptive only, no continuation on another node or retiming.',
                comparison='Same MI300X node and HIP ordinals only. Pool cap 750 W; separate regime. '
                           'Original E41 first-pass denominator, masks, repeats and seeds. Report original and '
                           'supplementary conservative A/A-resolved counts separately; no primary filtering.')


def inventory(tag):
    current = tag in ('d12-inventory', 'd12-inventory2', 'd12-alt-inventory')
    folder = (DATA.with_name('codex-burst12') if current else DATA) / 'jobs' / tag / 'out'
    record = read(folder / 'receipt.json')
    require(record['idle'] and record['matches'] and not record['cpu_only'] and 'command_sha256' not in record
            and record['id'] == (folder / 'id').read_text().strip() == (folder / 'started').read_text().strip()
            and (folder / 'result').read_text() in ('0\n', '3\n')
            and record['node_sha256'] == record['binding']['node_sha256'] == sha((folder / 'node').read_bytes().strip())
            and record['worker'] == sha((folder / 'worker.py').read_bytes()), 'unverified inventory')
    binding = record['binding']
    require(record.get('d21c') and (current or tag in ('inventory-300c', 'inventory-300c2')) and binding.get('d21b')
            and binding['node_sha256'] == binding['d21b']['node_sha256']
            and set(record['gpus'].split(',')) == set(binding['devices']) | set(binding['excluded'])
            and bool(record.get('pci_only')) == current
            and all(('pci' if current else 'product_witness') in card for card in binding['devices'].values()),
            'not a D21c allocation')
    ordinals = sorted(binding['devices'], key=int)
    d21.bus_map(dict(binding=binding, ordinals=ordinals), folder)
    return dict(binding=binding, ordinals=ordinals, idle_clocks=record['cards'], inventory=tag,
                inventory_sha256=sha((folder / 'receipt.json').read_bytes()))


def build_files(args, data, hardware=None):
    from w_register import verified

    abi = d21.ABIS[args.panel]
    build_dir, build = verified(args.build or 'build-' + abi)
    pack_dir, packet = verified(args.pack or 'pack-' + args.panel.lower())
    host_dir, host = verified('host-cdna')
    libraries = {Path(name).name: digest for digest, name in
                 (line.split() for line in (host_dir / 'host.sha256').read_text().splitlines())}
    hashes = {Path(name).name: digest for digest, name in
              (line.split() for line in (build_dir / (abi + '.sha256')).read_text().splitlines())}
    original = data['build']
    expected = [original['packets_sha256'], args.panel + '.packets']
    require(host['cpu_only'] and build['cpu_only'] and packet['cpu_only'] and hashes['probe.cpp'] == original['probe_source']
            and hashes['pack.cpp'] == original['pack_source'] and len(libraries) == 3 and libraries.items() <= hashes.items()
            and (pack_dir / (args.panel + '.sha256')).read_text().split() == expected, 'source, runtime or packet mismatch')
    files = {'stage/' + name: sha((Path(__file__).parent / name).read_bytes()) for name in ('d21.py', 'w.py')}
    files.update({f'd21/{abi}/{name}': hashes[name] for name in ('pack', 'probe', 'pack.cpp', 'probe.cpp')})
    files.update({f'build-gfx942/{folder}/{name}': hashes[name] for folder, name in
                  [('library', 'libhipblaslt.so'), ('tensilelite', 'libtensilelite-host.so')]})
    files['d21/tools/perfwave9/worker.py'] = sha(pinned(EXPORT, 'eval11', 'tools/perfwave9/worker.py'))
    files[f'd21/panels/{args.panel}.json'] = sha(pinned(EXPORT, 'eval11', f'graph/eval11/{args.panel.lower()}-jobs.json'))
    files[f'd21/panels/{args.panel}.tsv'] = files[f'd21/{abi}/{args.panel}.packets'] = expected[0]
    if hardware is not None:
        require(hardware['binding']['device'] == 'mi300x' and hashes['libamdhip64.so'] == hardware['binding']['hip_sha256'],
                'missing MI300X runtime binding')
        files[f"jobs/{hardware['inventory']}/receipt.json"] = hardware['inventory_sha256']
    return files


def tag(panel, action, inventory=''):
    prefix = 'd12' if inventory.startswith('d12-') else 'd21'
    return f'{prefix}-{panel.lower()}-{action}'


def register(args, data, source):
    from d21_read import replay

    panel, action = args.panel, args.action
    hardware = inventory(args.inventory)
    plan = catalog(panel, data, source, list(map(int, hardware['ordinals'])))
    destination = 'burst11'
    if args.inventory.startswith('d12-'):
        destination = 'burst12'
        plan.update(schema='burst12/d21/1', deadline='2026-12-18T15:00:00-08:00')
    files = build_files(args, data, hardware)
    plan.update(hardware, action=action, kind='gate' if action == 'gate' else 'timed', files=files,
                commands={tag(panel, action, args.inventory): ['python3', '-B', '../../stage/d21.py', panel, action]},
                worker_sha256=sha((ROOT / 'orchestration/slurm_worker.py').read_bytes()),
                readers={name: sha(Path(__file__).with_name(name).read_bytes())
                         for name in ('receipts.py', 'd21_register.py', 'd21_read.py')})
    for prior in STEPS[:STEPS.index(action)]:
        name = tag(panel, prior, args.inventory)
        folder, previous, proof = checked_job(name)
        require(previous == read(ROOT / f'graph/{destination}/{name}.json') and previous['files'] == files
                and all(plan[key] == previous[key] for key in plan if key not in ('commands', 'action', 'kind')),
                'prior or regime drift')
        report = replay(previous, folder, proof, data)
        plan[prior + '_receipt'] = report
        for path in ['receipt.json', *[str(path.relative_to(folder)) for path in folder.glob('*/gpu*-*.json')]]:
            files['jobs/' + name + '/' + path] = sha((folder / path).read_bytes())
    return plan


def main(args):
    frame, data, release, source = kit(args.panel)
    if args.action == 'catalog':
        return catalog(args.panel, data, source, list(range(8)))
    plan = register(args, data, source)
    if not args.check and not args.seal:
        return plan
    from d21_read import replay

    folder, frozen, evidence = checked_job(tag(args.panel, args.action, args.inventory))
    require(frozen == plan, 'job does not reproduce')
    require(not args.seal or args.action == 'st', 'only seal complete S/T')
    if args.inventory.startswith('d12-') and args.action == 'st' and not args.seal:
        path = f'polymorphic-tensile/graph/burst12/d12-{args.panel.lower()}-commitment.json'
        require(parse(git('show', 'origin/pt/codex-burst12:' + path)) ==
                replay(plan, folder, evidence, data, frame, release, seal=True), 'unpublished or different seal')
    return replay(plan, folder, evidence, data, frame, release, seal=args.seal)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel', choices=d21.ABIS)
    parser.add_argument('action', choices=('catalog', *STEPS))
    parser.add_argument('--build')
    parser.add_argument('--pack')
    parser.add_argument('--inventory', default='inventory-cdna')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--seal', action='store_true')
    print(json.dumps(main(parser.parse_args()), indent=2, sort_keys=True, allow_nan=False))
