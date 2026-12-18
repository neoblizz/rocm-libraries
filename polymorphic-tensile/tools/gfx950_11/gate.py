#!/usr/bin/env python3
"""Usage: bash tools/gfx950_11/gate.sh submit|status|fetch; python3 -B -m gfx950_11.gate receipt [--write --ledger]"""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys


CASE = 'p5-3'
CONTROL = '52082d3d9c87eea064c2027e032e46020443debec98c915132610321cc0fcb08'
PRICES = '99098cee97ea6c1bb4d6130f5c5ade58489b46b2bfa12ae3ccb8d333afad3352'


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def control():
    from cover11 import wire
    from gfx950_11 import price, release
    from graph_origami.evidence import parse, sha
    from perfwave9 import trace

    check(sha(price.OUTPUT.read_bytes()) == PRICES, 'not frozen P2')
    prices = parse(price.OUTPUT.read_bytes())
    for path in (release.BUILD, release.PLAN, release.EXPOSURE):
        check(prices['sources'][path.name] == sha(path.read_bytes()), 'not frozen release')
    plan = parse(release.PLAN.read_bytes())
    row, = [item for item in plan['rows'] if item['id'] == CASE]
    identity, = [item for item in parse(release.EXPOSURE.read_bytes())['identities'] if item['uid'] == row['uid']]
    check(identity['problems'] == [row['problem']] and all(identity[key] == row[key] for key in ('body', 'symbol', 'index')),
          'unreserved control')
    arms = plan['packets'][CASE]
    wire.identity(row, plan['kernels'][row['uid']])
    text = wire.command(row, {'Q': arms['S'], 'W': arms['T']}, [])
    case, ends, pairs = trace.decode(text)
    data = (text + '\n').encode()
    check(case == CASE and list(ends) == ['Q', 'W'] and not pairs and sha(data) == CONTROL, 'not P4')
    return data, identity


def match(prior, actual):
    for key in ('node_sha256', 'bus_sha256', 'pci_match', 'pci_id', 'agent_chip', 'agents', 'hip', 'hip_sha256',
                'driver', 'rocm', 'worker_sha256', 'inventory_sha256', 'idle'):
        check(actual.get(key) == prior[key], key)
    before, = prior['cards'].values()
    card, = actual['cards'].values()
    for key in ('sku', 'power_cap_w', 'compute_mode', 'memory_mode'):
        check(card[key] == before[key], key)
    check(actual['idle'] and actual['pci_match'] and card['sclk_mhz'] > 0 and card['mclk_mhz'] > 0, 'idle PCI guard')


def verify_tables(worker, build, job):
    tables = {name: digest for name, digest in build['files'].items() if name.startswith('tables/')}
    check(tables == {'tables/' + path.name: worker.digest(path) for path in (job / 'tables').iterdir()}, 'release')


def verify_libraries(worker, build, root, binary):
    libraries = {'libhipblaslt.so': root / 'build/library', 'libtensilelite-host.so': root / 'build/tensilelite',
                 'libamdhip64.so': Path(os.environ['ROCM_PATH']) / 'lib'}
    for name, folder in libraries.items():
        check(worker.digest(folder / name) == build['objects'][name], name)
    linked = worker.probe('linked', 'ldd', str(binary))
    check(linked and 'not found' not in linked, 'dependencies')
    for name, folder in libraries.items():
        paths = re.findall(r'^\s*' + re.escape(name) + r'(?:\.\d+)*\s+=>\s+(\S+)', linked, re.M)
        check(len(paths) == 1 and (folder / name).samefile(paths[0]), 'linked ' + name)


def verify_objects(worker, build, root, job):
    verify_tables(worker, build, job)
    binary = job / 'probe'
    check(worker.digest(binary) == build['objects']['probe'], 'probe')
    verify_libraries(worker, build, root, binary)


def compute():
    root = Path.home() / 'pt-data/codex-gfx950-11'
    check(Path.cwd() == root / 'gate' and os.environ.get('PT_CPU_ONLY') == '0'
          and os.environ.get('SLURM_JOB_NAME') == 'pt-p5-gate' and os.environ.get('SLURM_JOB_GPUS', '').isdigit()
          and os.environ.get('SLURM_JOB_ID', '').isdigit() and 'PT_PERFWAVE_FROZEN' not in os.environ, 'allocation')
    import inventory
    import slurm_worker as worker

    job = root / 'jobs/build-03'
    record = dict(stage='pin', dispatched=False)
    try:
        check(worker.digest(Path('prices.json')) == PRICES and worker.digest(Path('control')) == CONTROL, 'pin')
        prices = json.loads(Path('prices.json').read_bytes())
        check(worker.digest(Path('inventory.json')) == prices['inventory_sha256'] and
              worker.digest(Path('build.json')) == prices['sources']['build.json'], 'receipt')
        public = json.loads(Path('inventory.json').read_bytes())
        private = root / 'inventory/receipt.json'
        check(worker.digest(private) == public['raw_sha256'] and worker.digest(Path(worker.__file__)) == public['worker_sha256']
              and worker.digest(Path(inventory.__file__)) == public['inventory_sha256'], 'inventory')
        record['stage'] = 'release'
        verify_objects(worker, json.loads(Path('build.json').read_bytes()), root, job)
        record['stage'] = 'hardware'
        check(inventory.sha(os.environ['SLURMD_NODENAME']) == public['binding']['node_sha256'], 'node')
        actual = inventory.observe(worker)
        record['hardware'] = actual
        match(json.loads(private.read_bytes()), actual)
        bus = json.loads(Path('hip').read_bytes())['bus'].lower()
        check(inventory.sha(bus) == public['binding']['bus_sha256'], 'bus')
        env = dict(os.environ, PT_GPU='0', PT_PERFWAVE_BUS=bus, HIPBLASLT_TENSILE_LIBPATH=str(job / 'tables'))
        record.update(stage='probe', dispatched=True)
        with Path('probe.out').open('xb') as out, Path('probe.err').open('xb') as err:
            status = subprocess.run([job / 'probe', 'gate'], input=Path('control').read_bytes(), env=env,
                                    stdout=out, stderr=err, timeout=90)
        record.update(returncode=status.returncode, stdout=worker.digest(Path('probe.out')),
                      stderr=worker.digest(Path('probe.err')))
        check(status.returncode == 0, 'probe failed')
        record['stage'] = 'audit_required'
    finally:
        Path('check.json').write_text(json.dumps(record, sort_keys=True) + '\n')


def audit(text, command, binding):
    from perfwave9 import trace

    lines = iter(text.splitlines())
    fields = next(lines).split()
    hip = binding['hip']
    check(fields[:5] == ['DEVICE', 'gfx950', '256', str(hip['runtime']), str(hip['driver'])]
          and len(fields) == 6 and int(fields[5]) > 0, 'probe device')
    result = trace.validate(lines, dict(command=command), timed=False)
    check(next(lines, None) is None and not result['pairs'], 'unexpected output')
    return result


def collect(folder):
    from gfx950_11 import receipt
    from graph_origami.evidence import git, parse, sha

    command, identity = control()
    pin = (folder / 'pin').read_text().strip()
    check(re.fullmatch('[0-9a-f]{40}', pin) and git('rev-parse', pin) == pin, 'tool pin')
    check((folder / 'control').read_bytes() == command and (folder / 'id').read_bytes() == (folder / 'started').read_bytes(),
          'different command or allocation')
    for name in ('gate.py', 'inventory.py'):
        original = subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/tools/gfx950_11/{name}'])
        check((folder / name).read_bytes() == original, 'different tool')
    status = int((folder / 'result').read_text())
    report = dict(schema='gfx950-11/untimed/1', case=CASE, tools=pin, command=CONTROL, prices=PRICES,
                  exposure=identity, transport={'Q': 'S', 'W': 'T'}, timing_pairs=[], measured_delta=None,
                  job_exit=status, passed=False, retry=False, timing_admitted=False)
    record = folder / 'check.json'
    if not record.exists():
        check(status != 0, 'missing guard')
        return dict(report, stage='no_completed_guard', dispatched=None)
    checkup = parse(record.read_bytes())
    report.update(stage=checkup['stage'], dispatched=checkup['dispatched'], guard_sha256=sha(record.read_bytes()))
    if checkup['dispatched']:
        actual = checkup['hardware']
        binding = receipt.identity(actual)
        check(binding == parse(receipt.OUTPUT.read_bytes())['binding'], 'wrong live binding')
        card, = actual['cards'].values()
        report.update(binding=binding, idle=actual['idle'], sclk_mhz=card['sclk_mhz'], mclk_mhz=card['mclk_mhz'])
    if 'returncode' in checkup:
        for stream in ('out', 'err'):
            check(sha((folder / ('probe.' + stream)).read_bytes()) == checkup['std' + stream], 'probe stream')
        report.update(probe_exit=checkup['returncode'], stdout=checkup['stdout'], stderr=checkup['stderr'])
    if status == 0:
        check(report['probe_exit'] == 0 and report['stage'] == 'audit_required', 'job status')
        result = audit((folder / 'probe.out').read_text(), command.decode(), report['binding'])
        report.update(stage='audited', passed=not result['failed'], **result)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('command', 'compute', 'receipt'))
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    if args.action == 'command':
        sys.stdout.buffer.write(control()[0])
    elif args.action == 'compute':
        compute()
    else:
        from gfx950_11 import census
        from graph_origami.evidence import encode, sha
        from perfwave9.panel import save

        output = census.OUT / 'gate.json'
        folder = census.DATA / 'gate/out'
        report = collect(folder)
        save(output, encode(report), args.write)
        if report['stage'] == 'audited':
            target = output.with_suffix('.txt')
            save(target, (folder / 'probe.out').read_bytes(), args.write)
        print(sha(output.read_bytes()), report['stage'], 'pass' if report['passed'] else 'refused')
        if args.ledger:
            census.ledger('gate', output, {key: report[key] for key in ('case', 'stage', 'passed', 'timing_admitted')})


if __name__ == '__main__':
    main()
