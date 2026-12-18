"""Usage: python3 -B tools/burst11/w_register.py BUILD_JOB {gate,timed,counter} [--after-cache [--readmit ea|sq|size]]."""

import argparse
import json
from pathlib import Path
import subprocess

from w import CASES, MANIFEST, require, sha


DATA = Path.home() / 'pt-data/codex-burst11'
ROOT = Path(__file__).resolve().parents[2]
SNAP = DATA / 'snap3/cpu11/polymorphic-tensile'
FREEZE = '3a1b9fb43ac20aa600acae1f5795a387a1822e12'
COUNTER_PIN = '2c7b74e7d14d3ade7a16351ba93b7eb3f167306c'
COUNTER_SHA = '2e20022af7b64a866db01c80ca0e13cc32a8b5262f6793ae61cb2ffbd91158ec'
GROUPS = {'cache': ['GL2C_HIT', 'GL2C_MISS'], 'ea': ['GL2C_EA_RDREQ', 'GL2C_EA_WRREQ'],
          'sq': ['SQ_WAVES', 'SQ_INSTS_VALU'],
          'size': ['GL2C_EA_RDREQ_32B', 'GL2C_EA_RDREQ_64B', 'GL2C_EA_RDREQ_128B']}


def verified(tag):
    directory = DATA / 'jobs' / tag / 'out'
    record = json.loads((directory / 'receipt.json').read_bytes())
    require(record['returncode'] == 0 and (directory / 'result').read_text() == '0\n' and
            record['id'] == (directory / 'id').read_text().strip(), 'incomplete job: ' + tag)
    return directory, record


def gate_files(tag, binding):
    directory, record = verified(tag)
    require(record['binding'] == binding, 'wrong gate binding')
    checked = json.loads(subprocess.check_output(['tools/gfx1201_10/cpu.sh', '-m', 'cpu11.w2', 'gate', directory],
                                                 cwd=SNAP))
    return gate_digests(tag, directory, checked)


def gate_digests(tag, directory, checked):
    require(checked['freeze'] == FREEZE and list(checked['transcripts']['gate']) == CASES, 'incomplete gate')
    files = {f'jobs/{tag}/gate/{case}.{suffix}': sha(directory / 'gate' / f'{case}.{suffix}')
             for case in CASES for suffix in ['stdout', 'stderr']}
    files.update({'sdk/opt/rocm-7.1.0/' + name: digest for name, digest in
                  json.loads((directory / 'profile.json').read_bytes()).items()})
    return files


def plan(args):
    build, compiled = verified(args.build)
    _, inventory = verified('binding-zero')
    binding = inventory['binding']
    require(compiled['cpu_only'] and binding['node_sha256'] == json.loads(
        (ROOT / 'graph/burst11/gfx1201-inventory.json').read_bytes())['node_sha256'], 'build or node drift')
    hashes = {Path(name).name: digest for filename in ('host.sha256', 'w.sha256')
              for digest, name in (line.split() for line in (build / filename).read_text().splitlines())}
    require(hashes['libamdhip64.so'] == binding['hip_sha256'], 'HIP runtime changed')
    files = {'stage/w.py': sha(Path(__file__).with_name('w.py')), 'kit/SHA256SUMS': MANIFEST,
             'build-gfx1201/library/libhipblaslt.so': hashes['libhipblaslt.so'],
             'build-gfx1201/tensilelite/libtensilelite-host.so': hashes['libtensilelite-host.so']}
    files.update({'kit/' + name: hashes[name] for name in ['events.cpp', 'staging.hpp', 'pt9events']})
    if args.kind != 'gate':
        files.update(gate_files(args.gate, binding))
    groups = GROUPS if args.kind == 'counter' else {args.kind: []}
    names = (ROOT / 'graph/burst11/gfx1201-counters.txt').read_text().splitlines()
    require(all(set(metrics) <= set(names) for metrics in groups.values()), 'counter not listed')
    commands = {args.prefix + '-' + mode: ['python3', '-B', '../../stage/w.py', mode] for mode in groups}
    return dict(kind=args.kind, commands=commands, groups=groups, files=files, binding=binding, ordinals=['0'],
                cases=CASES, forecast=FREEZE, reader='410a0f6dbe327315df7dbbbc02f4222886d018d9',
                counter_pin=COUNTER_PIN, counter_forecast_sha256=COUNTER_SHA,
                worker_sha256=sha(ROOT / 'orchestration/slurm_worker.py'),
                control='W2a: s000..3 all first, fresh process repeats, cpu11.contrast.panel .035 floor; Linux only',
                counters='760 ordered GEMMs per process; retain 45:760:5; cpu11.w2.shifts, no timestamp labels',
                gate='five arms; exact PICK/packet/module and all output checks; stop on any failure')


def remaining(current):
    from receipts import checked_job

    _, original, _ = checked_job('w-cache')
    require(current['kind'] == 'counter' and current == dict(original, worker_sha256=current['worker_sha256'])
            and set(current['groups']) == {'cache', 'ea', 'sq', 'size'}, 'different W2 counter registration')
    return dict(current, commands={key: argv for key, argv in current['commands'].items() if key != 'w-cache'},
                groups={key: values for key, values in current['groups'].items() if key != 'cache'},
                deadline='2026-12-18T06:00:00-08:00')


def idle_refusal(folder, current):
    from receipts import read, sha as digest

    expected = {'id', 'started', 'node', 'batch.sh', 'worker.py', 'result', 'job.log', 'use', 'pids', 'tools',
                'orchestration/bin/ptq', 'freeze.json', 'prior.json', 'receipt.json'}
    require({str(path.relative_to(folder)) for path in folder.rglob('*') if path.is_file()} == expected,
            'unexpected files: possible dispatch')
    record = read(folder / 'receipt.json')
    require(record['idle'] is False and not record['cpu_only'] and record['device'] == 'gfx1201'
            and record['id'] == (folder / 'id').read_text().strip() == (folder / 'started').read_text().strip()
            and record['worker'] == current['worker_sha256'] == sha(folder / 'worker.py')
            and record['node_sha256'] == current['binding']['node_sha256'] == digest((folder / 'node').read_bytes().strip())
            and not {'command_sha256', 'binding', 'returncode'} & record.keys()
            and (folder / 'result').read_text() == '1\n'
            and (folder / 'job.log').read_text().strip() == 'busy, missing telemetry or wrong device',
            'not a pre-payload idle refusal')
    return record['id']


def readmit(current, mode):
    from receipts import git, parse, read

    tag = 'w-' + mode
    folder = DATA / 'jobs' / tag / 'out'
    prior = read(folder / 'prior.json')
    pin, name = prior['commit'], prior['prediction']
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-burst11')
    registry = parse(git('show', pin + ':polymorphic-tensile/orchestration/ledger/frozen.json'))
    require(name == 'polymorphic-tensile/graph/burst11/w-counter-d21c.json'
            and read(folder / 'freeze.json') == current and current['kind'] == 'counter'
            and (folder / 'freeze.json').read_bytes() == git('show', pin + ':' + name)
            and sha(folder / 'freeze.json') == prior['sha256'] == registry[name]['sha256'], 'not the B39 command')
    job = idle_refusal(folder, current)
    files = current['files'].copy()
    for filename in ('receipt.json', 'result', 'use', 'pids', 'job.log', 'prior.json', 'freeze.json'):
        files[f'jobs/{tag}/{filename}'] = sha(folder / filename)
    proof = dict(job=job, tag=tag, prior=prior, rule='Same node, one more admission only; no dispatch retry.')
    return dict(current, files=files, commands={tag + '2': current['commands'][tag]},
                groups={mode: current['groups'][mode]}, idle_refusal=proof)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build')
    parser.add_argument('kind', choices=('gate', 'timed', 'counter'))
    parser.add_argument('--gate', default='w-gate')
    parser.add_argument('--prefix', default='w')
    parser.add_argument('--after-cache', action='store_true')
    parser.add_argument('--readmit', choices=('ea', 'sq', 'size'))
    args = parser.parse_args()
    current = plan(args)
    if args.after_cache:
        current = remaining(current)
    if args.readmit:
        require(args.after_cache, 'readmission requires the B39 plan')
        current = readmit(current, args.readmit)
    print(json.dumps(current, sort_keys=True, indent=2))
