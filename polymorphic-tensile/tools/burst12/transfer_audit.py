"""Usage: masked python3 -B -m burst12.transfer_audit gate|first|repeat [--check], seal or reveal."""

from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from statistics import median
import sys

from burst11 import receipts
from burst12 import profile, transfer, verify95
from burst12.equality import DATA, PUBLIC
from graph_origami.evidence import ROOT, encode, parse, require, sha
from perfwave9 import trace
from perfwave9.panel import compact


PHASES = ('gate', 'first', 'repeat')
HERE = Path(__file__).resolve().parent
STAGED = {'transfer_gpu.py': HERE / 'transfer_gpu.py', 'perf_worker.py': ROOT / 'tools/perfwave9/worker.py',
          'w.py': ROOT / 'tools/burst11/w.py'}
COMMITMENT = 'equality-commitment.json'


def artifacts():
    build = parse((PUBLIC / 'equality-build.json').read_bytes())
    proof = parse((PUBLIC / 'equality-screen.json').read_bytes())['proof']
    require(proof['builds'] == profile.sha(PUBLIC / 'equality-build.json'), 'different builds')
    files = {'stage/' + name: profile.sha(path) for name, path in STAGED.items()}
    files.update({'jobs/m12-list/receipt.json': profile.INVENTORY, 'jobs/m12-packets/receipt.json': proof['receipt']})
    for path, digest in {**proof['files'], **proof['sources']}.items():
        files['jobs/m12-packets/' + path] = digest
    for name, item in build.items():
        for path, digest in item['files'].items():
            if path.startswith('tables/'):
                files[f'jobs/m12-build-{name}/{path}'] = digest
    for library in ('library/libhipblaslt.so', 'tensilelite/libtensilelite-host.so'):
        files['equality-build/build/' + library] = proof['host'][Path(library).name]
    return files, proof['host']


def tag(phase):
    return 'm12-eq-' + phase


def tags(phase):
    return [tag(phase) + suffix for suffix in ('', '-b', '-c')]


def manifest(phase):
    release, digest = transfer.frozen('equality-verified.json')
    require(verify95.verify() == release, 'different verifier or input')
    panel, _ = transfer.frozen('equality-draw.json')
    order = panel['repeat' if phase == 'repeat' else 'first']
    files, libraries = artifacts()
    prior = {}
    gates = {}
    for step in PHASES[:PHASES.index(phase)]:
        report, _ = transfer.frozen('equality-' + step + '-receipt.json')
        require(report['verification'] == digest and report['phase'] == step, 'wrong receipt')
        attempt = report['proof']['tag']
        prior[step] = dict(job=report['proof']['job'], end=report['proof']['end'], evidence=sha(encode(report)))
        files['jobs/' + attempt + '/receipt.json'] = report['proof']['hashes']['receipt.json']
        for name, checksum in report['batches'].items():
            files[f'jobs/{attempt}/batches/{name}.json'] = checksum
        if step == 'gate':
            gates = {case: report['gates'][case] for case in order}
    return dict(schema='burst12/p5/1', phase=phase, kind='gate' if phase == 'gate' else 'timed',
                worker_sha256=profile.sha(ROOT / 'orchestration/slurm_worker.py'), files=files, libraries=libraries,
                binding=panel['binding'], ordinals=['0'], verification=digest, prior=prior, gates=gates,
                order=order, jobs={case: panel['jobs'][case] for case in order}, deadline='2026-12-18T15:00:00-08:00',
                commands={name: ['python3', '-B', '../../stage/transfer_gpu.py', phase] for name in tags(phase)},
                retries='C32: only for documented hardware or idle refusal before payload; no retiming')


def prior_refusal(folder, registered):
    refused = receipts.read(folder / 'receipt.json')
    require((folder / 'result').read_text() != '0\n' and not (folder / 'batches').exists()
            and not (folder / 'orchestration/ledger/ledger.jsonl').exists() and 'returncode' not in refused
            and (folder / 'freeze.json').read_bytes() == encode(registered)
            and refused['worker'] == registered['worker_sha256'] == profile.sha(folder / 'worker.py')
            and refused['id'] == (folder / 'started').read_text().strip() == (folder.parent / 'id').read_text().strip(),
            'payload or different reservation')
    if 'binding' in refused:
        actual = refused['binding']
        preflight = receipts.read(folder / 'preflight.json')
        expected = parse(encode(registered['binding']))
        bus = sha(receipts.read(folder / 'hip0')['bus'].encode())
        require(bus != expected['devices']['0']['bus_sha256'], 'not a different bus')
        expected['devices']['0']['bus_sha256'] = bus
        require(preflight == {key: value for key, value in refused.items() if key != 'end'} and actual == expected
                and dict(receipts.read(folder / 'pci0.json'), global_pool_kib=301973504) == actual['devices']['0']['pci']
                and 'ValueError: not the registered measurement' in (folder / 'job.log').read_text(), 'not bus refusal')
    else:
        require('command_sha256' not in refused and not (folder / 'preflight.json').exists()
                and (not refused['idle'] or not refused['matches']), 'not hardware or idle refusal')
    return dict(job=refused['id'], receipt=profile.sha(folder / 'receipt.json'),
                reason='different_bus' if 'binding' in refused else 'idle_or_device')


def capture(phase):
    attempts = [name for name in tags(phase) if (DATA / 'jobs' / name).exists()]
    require(attempts and attempts == tags(phase)[:len(attempts)], 'unknown job or gap')
    folder, plan, proof = receipts.checked_job(attempts[-1])
    registered, digest = transfer.frozen(tag(phase) + '.json')
    proof['refusals'] = [prior_refusal(DATA / 'jobs' / name / 'out', registered) for name in attempts[:-1]]
    require(plan == registered == manifest(phase) and proof['prior']['sha256'] == digest
            and all(receipts.stamp(prev['end']) < receipts.stamp(proof['start']) for prev in plan['prior'].values()),
            'different run or acquisition order')
    bus = receipts.read(folder / 'hip0')['bus']
    card = profile.binding()['devices']['0']
    require(sha(bus.encode()) == card['bus_sha256'] and profile.binding() == plan['binding']
            and dict(receipts.read(folder / 'pci0.json'), global_pool_kib=301973504) == card['pci'], 'PCI drift')
    return folder, plan, proof


def clocks(path, start, end):
    readings = [parse(line) for line in path.read_bytes().splitlines()]
    stamps = [receipts.stamp(row['time']) for row in readings]
    require(stamps and stamps == sorted(stamps) and start <= stamps[0] <= stamps[-1] <= end, 'clock chronology')
    result = dict(samples=len(stamps), sha256=profile.sha(path))
    for field in ('sclk_mhz', 'mclk_mhz'):
        values = [row[field] for row in readings if field in row]
        require(values and min(values) > 0, 'missing clock')
        result[field] = dict(n=len(values), minimum=min(values), median=median(values), maximum=max(values))
    return result


def replay(phase):
    folder, plan, proof = capture(phase)
    timed = phase != 'gate'
    root = folder / 'batches'
    batches, data, gates = {}, {}, {}
    start, end = receipts.stamp(proof['start']), receipts.stamp(proof['end'])
    previous = start
    require(Counter(path.suffix for path in root.iterdir()) == dict.fromkeys(('.out', '.err', '.json'), len(plan['order'])),
            'unexpected batch files')
    for index, case in enumerate(plan['order']):
        name = f'gpu0-{index:04}'
        path = root / name
        meta = receipts.read(path.with_suffix('.json'))
        raw = path.with_suffix('.out').read_bytes()
        job = plan['jobs'][case]
        require(meta['release'] == 'm12-build-' + job['release'] + '/tables' and meta['gpu'] == meta['returncode'] == 0
                and meta['cases'] == meta['attempted'] == meta['completed'] == [case] and meta['replicate'] == (phase == 'repeat')
                and not path.with_suffix('.err').read_bytes() and meta['stderr_sha256'] == sha(b'')
                and meta['stdout_sha256'] == sha(raw), 'batch drift')
        if timed:
            finish = receipts.stamp(meta['finished'])
            require(previous <= receipts.stamp(meta['started']) < finish <= end, 'overlap or clock drift')
            previous = finish
        else:
            require('started' not in meta and 'finished' not in meta, 'unexpected timing')
        lines = raw.decode().splitlines()
        fields = lines[0].split()
        require(fields[:5] == ['DEVICE', 'gfx950', '256', '70253211', '70253211'] and len(fields) == 6
                and int(fields[5]) == plan['binding']['max_mhz'] * 1000, 'probe device')
        stream = iter(lines[1:])
        row = trace.validate(stream, job, timed)
        require(next(stream, None) is None and not row['failed'] and set(row['gates']) == {'S', 'T'}
                and set(row['pairs']) == ({'ST'} if timed else set()), 'incomplete case')
        gates[case] = [line for line in lines if line.startswith('GATE ')]
        require(not timed or gates[case] == plan['gates'][case], 'in-suite change')
        data[case] = row
        batches[name] = profile.sha(path.with_suffix('.json'))
    require(data.keys() == plan['jobs'].keys(), 'different roster')
    report = dict(phase=phase, verification=plan['verification'], proof=proof, batches=batches, cases=len(data),
                  clocks=clocks(folder / 'clocks.jsonl', start, end), trace_sha256=sha(compact(data)),
                  gates=gates if not timed else {}, links=profile.sha(folder / 'links'))
    return report, data


def seal(reveal):
    from burst12.score95 import labels, score

    panel, digest = transfer.frozen('equality-draw.json')
    prices, price_hash = transfer.frozen('equality-prices.json')
    records = {}
    reports = {}
    for phase in PHASES:
        report, records[phase] = replay(phase)
        if phase in ('gate', 'first'):
            require(report == transfer.frozen('equality-' + phase + '-receipt.json')[0], 'changed prerequisite')
        reports[phase] = report
    rows = labels(panel, records)
    raw = b''.join(compact(row) for row in rows)
    lock = dict(labels_sha256=sha(raw), draw=digest, prices=price_hash, trace_sha256=sha(compact(records)),
                receipts={step: sha(encode(report)) for step, report in reports.items()}, repeat=reports['repeat'])
    path = DATA / 'equality-labels.jsonl'
    if not path.exists():
        with path.open('xb') as stream:
            stream.write(raw)
    require(path.read_bytes() == raw, 'labels changed')
    if not reveal:
        return lock
    require(lock == transfer.frozen(COMMITMENT)[0], 'missing or different published commitment')
    (PUBLIC / path.name).write_bytes(raw)
    (PUBLIC / 'equality-trace.json').write_bytes(compact(records))
    return score(panel, prices, rows)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=(*PHASES, 'seal', 'reveal'))
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.action in PHASES:
        output = replay(args.action)[0] if args.check else manifest(args.action)
    else:
        output = seal(args.action == 'reveal')
    sys.stdout.buffer.write(encode(output))
