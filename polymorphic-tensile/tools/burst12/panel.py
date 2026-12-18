"""Usage: tools/gfx1201_10/cpu.sh tools/burst12/panel.py w|v gate|timed [--check [--chunks N]|--seal|--reveal]."""

import argparse
from importlib import import_module
from pathlib import Path
import sys

from burst12 import controls
from cpu11 import contrast, evaluate, wire
from graph_origami.evidence import ROOT, encode, parse, require, sha, verified
from perfwave9.panel import compact

receipts = controls.receipts
transport = import_module('w_panel')
observer = import_module('w_gates')
baseline = import_module('w_bind')
DATA = controls.DATA
PUBLIC = controls.PUBLIC
HERE = Path(__file__).resolve().parent
END = '2026-12-18T13:00:00-08:00'
QUALIFIED = 'c8f916f24fe5d5df0c758d63499bd21a4d48f558bab3938c860ba6fd98bb7531'
W3C = 'b841f74aa3415b66a2237e05935ac57ce46d4234'
FORECAST = '5c5eb788ff86798909bb305b78073cd34e6ebc1ae4d0b3659ea3bbe0fe3f85ef'


def inputs(panel):
    if panel == 'w':
        return baseline.inputs()
    from burst12 import variant
    return variant.inputs()


def price(panel, cases, jobs):
    if panel == 'w':
        raw = verified('graph/cpu11/held-w.json', W3C)
        require(sha(raw) == FORECAST, 'W3c changed')
    else:
        raw = verified(PUBLIC / 'v-forecast.json', 'origin/pt/codex-burst12')
    predicted = parse(raw)['rows']
    require(predicted.keys() == cases.keys(), 'unpriced cases')
    for (key, case), job in zip(cases.items(), jobs, strict=True):
        row = predicted[key]
        require(all(row[field] == case[field] for field in ('id', 'uid', 'index', 'code'))
                and job['id'] == key and sha(encode(job)) == row['command_sha256'], 'forecast launch mismatch')
    return sha(raw), predicted


def version(panel):
    return 'v2' if panel == 'v' else panel


def plan(panel, kind):
    qualification = (PUBLIC / 'qualification.json').read_bytes()
    require(sha(qualification) == QUALIFIED and parse(qualification)['decision']['numerical_gate'], 'no qualification')
    frame, cases, _, jobs = inputs(panel)
    admitted = receipts.read(PUBLIC / 'r12-timed.json')
    gpu = controls.binding()
    require(gpu == admitted['binding'], 'moved device')
    files = {**admitted['files'], f'stage/{panel}_panel.py': sha((HERE.parent / 'burst11/w_panel.py').read_bytes()),
             'jobs/r12-timed/receipt.json': sha((DATA / 'jobs/r12-timed/out/receipt.json').read_bytes()),
             f'stage/{panel}-jobs.json': sha(compact(jobs))}
    if panel == 'w':
        folder, restored = controls.inventory('r12-images')
        report = (folder / 'images.json').read_bytes()
        require(restored['cpu_only'] and restored['returncode'] == 0 and restored['node_sha256'] == gpu['node_sha256']
                and report == (controls.OLD / 'w-images.json').read_bytes(), 'W images not reproduced')
        files['jobs/r12-images/images.json'] = sha(report)
        files.update({f'w-images/{name}.hsaco': name for name in parse(report)['images']})
    else:
        from burst12 import variant
        files.update(variant.artifacts(gpu))
    command = dict(replication=version(panel), kind=kind, cases=list(cases), qualification=QUALIFIED, binding=gpu,
                   jobs_sha256=sha(compact(jobs)), ordinals=['0'], files=files, deadline=END,
                   worker_sha256=sha((ROOT / 'orchestration/slurm_worker.py').read_bytes()),
                   reader_sha256=sha(Path(__file__).read_bytes()), primary=frame['primary'],
                   commands={tag: run for tag, run, _ in transport.chunks(list(cases), kind, version(panel))})
    if kind == 'timed':
        gates, _ = replay(panel, 'gate')
        require(encode(gates) == (PUBLIC / f'{panel}-gates.json').read_bytes(), 'incomplete or different gate')
        digest, _ = price(panel, cases, jobs)
        command.update(gates_sha256=sha(encode(gates)), forecast=digest,
                       release=sha((PUBLIC / f'r12-{version(panel)}-gate.json').read_bytes()))
        files.update({f"jobs/{item['tag']}/receipt.json": item['hashes']['receipt.json'] for item in gates['jobs']})
    return command


def replay(panel, kind, limit=None):
    frame, cases, proofs, roster = inputs(panel)
    jobs = {item['id']: item for item in roster}
    earlier = receipts.read(PUBLIC / 'qualification.json')['proofs']['timed']['end']
    report = dict(panel=panel, kind=kind, jobs=[], processes={})
    phases = transport.PHASES[kind]
    batches = list(transport.chunks(list(cases), kind, version(panel)))
    records = {phase: {} for phase in phases}
    first_gate = receipts.read(PUBLIC / f'r12-{version(panel)}-gate.json')
    frozen = receipts.read(PUBLIC / f'r12-{version(panel)}-{kind}.json')
    require(frozen['binding'] == first_gate['binding'] == controls.binding() and frozen['cases'] == list(cases)
            and frozen['primary'] == frame['primary'] and frozen['jobs_sha256'] == sha(compact(roster))
            and frozen['qualification'] == QUALIFIED and frozen['commands'] == {tag: cmd for tag, cmd, _ in batches},
            'wrong binding, roster or commands')
    if kind == 'timed':
        complete = (PUBLIC / f'{panel}-gates.json').read_bytes()
        require(frozen['gates_sha256'] == sha(complete) and frozen['forecast'] == price(panel, cases, roster)[0],
                'different gate or forecast')
        gates = parse(complete)
        earlier = gates['jobs'][-1]['end']
    if limit is not None:
        require(1 <= limit <= len(batches), 'invalid prefix')
    for tag, _, group in batches[:limit]:
        folder, actual, proof = receipts.checked_job(tag)
        require(actual == frozen and receipts.stamp(earlier) <= receipts.stamp(proof['start']) <
                receipts.stamp(proof['end']) <= receipts.stamp(END), 'chronology or freeze')
        phase = actual['commands'][tag][-2]
        require(sorted(path.stem for path in (folder / phase).glob('*.json')) == sorted(group), 'missing process')
        previous, pids, samples = proof['start'], set(), []
        name = receipts.read(folder / 'hip0')['product']
        for key in group:
            case = cases[key]
            stamp, previous, clocks = observer.process(folder, jobs[key], phase, previous, proof['end'], pids)
            samples.extend(clocks)
            path = folder / phase / key
            stdout, stderr = (path.with_suffix(ext).read_bytes() for ext in ('.stdout', '.stderr'))
            view = controls.view(stdout, actual['binding'], name)
            if panel == 'w':
                record = wire.receive(case, proofs[case['index']], phase, view, stderr)
                wire.replay(case, proofs[case['index']], record)
            else:
                from burst12 import variant
                record = variant.receive(case, phase, view, stderr)
            header = sha(record['header'].encode())
            if kind == 'timed':
                require(header == gates['processes']['gate/' + key]['header'], 'launch or output changed')
            report['processes'][f'{phase}/{key}'] = dict(tag=tag, receipt=stamp, header=header,
                                                        transcript=sha(stdout + b'\nSTDERR\n' + stderr))
            records[phase][key] = record
        proof.update(clocks=controls.w_read.clocks(samples), cases=group)
        report['jobs'].append(proof)
        earlier = proof['end']
    if limit is None or limit == len(batches):
        require(all(list(rows) == list(cases) for rows in records.values()), 'incomplete barrier')
    report.update(records_sha256=sha(compact(records)))
    return report, records


def materialize(panel, reveal):
    frame, cases, _, jobs = inputs(panel)
    proof, records = replay(panel, 'timed')
    passes = [{key: contrast.measure(cases[key], row) for key, row in records[phase].items()} for phase in wire.EVENTS]
    labels = b''.join(compact(dict(id=key, first=passes[0][key], repeat=passes[1][key])) for key in cases)
    digest, prices = price(panel, cases, jobs)
    payloads = {'trace.json': compact(records), 'labels.jsonl': labels, 'receipts.json': encode(proof)}
    commitment = dict(panel=panel, n=len(cases), forecast=digest, timed=sha((PUBLIC / f'r12-{version(panel)}-timed.json').read_bytes()),
                      sha256={name: sha(raw) for name, raw in payloads.items()})
    if reveal:
        require(encode(commitment) == verified(PUBLIC / f'{panel}-commitment.json', 'origin/pt/codex-burst12'),
                'unpublished or changed seal')
    for name, raw in payloads.items():
        private = DATA / f'{panel}-{name}'
        if not reveal and not private.exists():
            with private.open('xb') as stream:
                stream.write(raw)
        require(private.read_bytes() == raw, 'changed acquisition')
        if reveal:
            (PUBLIC / f'{panel}-{name}').write_bytes(raw)
    if not reveal:
        return commitment
    if panel == 'w':
        return evaluate.evaluate(list(cases.values()), prices, *passes, frame['primary']['seed'])
    from burst12 import variant
    return variant.score(cases, prices, records, passes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel', choices=['w', 'v'])
    parser.add_argument('kind', choices=['gate', 'timed'])
    parser.add_argument('--chunks', type=int)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--seal', action='store_true')
    mode.add_argument('--reveal', action='store_true')
    args = parser.parse_args()
    if args.check:
        result, _ = replay(args.panel, args.kind, args.chunks)
    elif args.seal or args.reveal:
        require(args.kind == 'timed' and not args.chunks, 'seal only complete timing')
        result = materialize(args.panel, args.reveal)
    else:
        result = plan(args.panel, args.kind)
    sys.stdout.buffer.write(encode(result))
