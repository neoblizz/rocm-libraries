"""Usage: tools/gfx1201_10/cpu.sh tools/burst12/controls.py gate|probe|timed [--check]."""

import argparse
from importlib import import_module
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from add11 import reader
from burst12.probe import PAIRS
from cpu11 import resolution, w2, wire, witness
from graph_origami.evidence import ROOT, encode, parse, require, sha, verified

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'burst11'))
receipts = import_module('receipts')
w_counters = import_module('w_counters')
w_read = import_module('w_read')


DATA = Path.home() / 'pt-data/codex-burst12'
PUBLIC = ROOT / 'graph/burst12'
OLD = ROOT / 'graph/burst11'
END = '2026-12-18T10:30:00-08:00'
FIRST = '59b05038e1d81e004231f527ce3d854e5728b946fa88c07ac176524a8c4d3e39'


def inventory(tag):
    folder = DATA / 'jobs' / tag / 'out'
    record = receipts.read(folder / 'receipt.json')
    require(record['id'] == (folder / 'id').read_text().strip() == (folder / 'started').read_text().strip()
            == (folder.parent / 'id').read_text().strip() and record['worker'] == sha((folder / 'worker.py').read_bytes())
            and record['node_sha256'] == sha((folder / 'node').read_bytes().strip()), 'inventory custody')
    return folder, record


def binding():
    first, original = inventory('r12-inventory')
    folder, record = inventory('r12-list')
    actual = record['binding']
    previous = receipts.read(OLD / 'd25-timed.json')['binding']
    require(sha((first / 'receipt.json').read_bytes()) == FIRST and actual == original['binding']
            and actual['node_sha256'] not in (previous['node_sha256'], witness.B8_NODE)
            and actual['device'] == 'gfx1201' and actual['cu'] == 64 and actual['rocm'] == '7.1.0'
            and actual['hip_sha256'] == witness.HIP and record['idle'] and record['pci_only'] and record['matches']
            and (folder / 'result').read_text() == '0\n' and record['counters'] > 0, 'C2 hardware or SDK')
    for index, card in actual['devices'].items():
        pci = card['pci']
        require(all(pci[key] == witness.D25D[key] for key in ('vendor', 'device', 'revision', 'global_pool_kib'))
                and card['power_cap_w'] == 304 and card['runtime'] == 70125424 and
                card['bus_sha256'] == sha(receipts.read(folder / ('hip' + index))['bus'].encode()) and
                dict(receipts.read(folder / ('pci' + index + '.json')), global_pool_kib=16695296) == pci, 'D25d')
    return actual


def view(raw, gpu, reported):
    card = gpu['devices']['0']
    prefix = f"DEVICE gfx1201 32 {card['runtime']} {card['driver']} {gpu['max_mhz'] * 1000} "
    head, sep, body = raw.partition(b'\n')
    require(sep and reported and head == (prefix + reported).encode(), 'wire header not from admitted device')
    return (prefix + witness.RADEON).encode() + sep + body


def plan(action):
    pilot, _, _ = w2.inputs()
    gpu = binding()
    stage, job = inventory('r12-stage')
    require(job['cpu_only'] and job['node_sha256'] == gpu['node_sha256'] and job['returncode'] == 0, 'stage')
    files = {name: digest for digest, name in (line.split() for line in (stage / 'kit.sha256').read_text().splitlines())}
    legacy = receipts.read(OLD / 'd25-gate.json')
    require(all(files[name] == digest for name, digest in legacy['files'].items() if not name.startswith('jobs/'))
            and files['stage/w.py'] == sha((HERE.parent / 'burst11/w.py').read_bytes()), 'different probe')
    for tag in ('r12-inventory', 'r12-list', 'r12-stage'):
        files[f'jobs/{tag}/receipt.json'] = sha((DATA / f'jobs/{tag}/out/receipt.json').read_bytes())
    decision = parse(verified('graph/eval11/w-qualification.json', resolution.E56))
    require(all(decision[key] == value for key, value in resolution.LIMITS.items()) and
            decision['pilot'] == w2.FREEZE, 'different decision')
    decision.update(owner='codex-burst12', deadline=END, authority='C4', venue=gpu['node_sha256'])
    tag = 'r12-' + action
    check = action == 'probe'
    script = 'probe' if check else 'w'
    command = ['python3', '-B', f'../../stage/{script}.py', action]
    if check:
        files['stage/probe.py'] = sha((HERE / 'probe.py').read_bytes())
        listed = (DATA / 'jobs/r12-list/out/counters').read_text().splitlines()
        require(all(set(pair) <= set(listed) for _, pair in PAIRS), 'not listed')
    previous = {}
    if action != 'gate':
        gate = audit('gate')
        previous['gate'] = sha(encode(gate))
        for name in gate['transcripts']['gate']:
            for suffix in ('stdout', 'stderr'):
                path = f'gate/{name}.{suffix}'
                files['jobs/r12-gate/' + path] = sha((DATA / 'jobs/r12-gate/out' / path).read_bytes())
    if action == 'timed':
        previous['probe'] = sha((PUBLIC / 'viability.json').read_bytes())
        files['jobs/r12-probe/receipt.json'] = sha((DATA / 'jobs/r12-probe/out/receipt.json').read_bytes())
    return dict(kind='counter' if check else action, binding=gpu, ordinals=['0'], deadline=END,
                commands={tag: command}, files=files, worker_sha256=sha((ROOT / 'orchestration/slurm_worker.py').read_bytes()),
                cases=['s000'] if check else [case['id'] for case in pilot['jobs']], forecast=w2.FREEZE,
                groups=dict(PAIRS) if check else {action: []}, decision=decision, previous=previous,
                rules='C3: five exposed pairs, positive wave control; C4: one trial, all four controls',
                predictions=sha(verified('graph/cpu11/w-pilot-forecast.jsonl', w2.FREEZE)))


def check_job(action):
    tag = 'r12-' + action
    directory, command, evidence = receipts.checked_job(tag)
    require(command == receipts.read(PUBLIC / (tag + '.json')) and command['binding'] == binding()
            and receipts.stamp(evidence['end']) <= receipts.stamp(END), 'plan or deadline')
    return directory, command, evidence


def audit(action):
    with TemporaryDirectory() as temporary:
        target = Path(temporary)
        proofs, transcripts = {}, {}
        for kind in (['gate'] if action == 'gate' else ['gate', 'timed']):
            directory, command, proof = check_job(kind)
            reported = receipts.read(directory / 'hip0')['product']
            verified_job, _ = w_read.passes('r12-' + kind, target)
            proofs[kind] = verified_job
            if kind == 'timed':
                require(receipts.stamp(proofs['gate']['end']) <= receipts.stamp(proof['start']), 'gate order')
            for phase in (['gate'] if kind == 'gate' else wire.EVENTS):
                transcripts[phase] = {}
                for key in command['cases']:
                    path = target / phase / (key + '.stdout')
                    raw = path.read_bytes()
                    transcripts[phase][key] = sha(raw + b'\nSTDERR\n' + path.with_suffix('.stderr').read_bytes())
                    path.unlink()
                    path.write_bytes(view(raw, command['binding'], reported))
        score = w2.read(target, 'gate' if action == 'gate' else 'events')
        result = dict(proofs=proofs, transcripts=transcripts, reader_transcripts=score['transcripts'])
        if action == 'timed':
            result.update(passes=score['passes'], decision=resolution.criterion(*score['passes']))
        return result


def event_counts(rows, metrics, waves):
    require(len(rows) == 760, 'incomplete GEMMs')
    stats = {}
    for index, name in enumerate(metrics):
        values = [row['counts'][index] for row in rows]
        positive = sum(value > 0 for value in values)
        stats[name] = dict(nonzero=positive, total=len(values), minimum=min(values), maximum=max(values),
                           all_positive=positive == len(values))
        if name == 'SQ_WAVES':
            stats[name].update(expected=waves, exact=sum(value == waves for value in values))
    return stats


def viability():
    folder, command, proof = check_job('probe')
    gpu = command['binding']
    pilot, cases, bindings = w2.inputs()
    key, phase = 's000', 'counter_first'
    case, packet = cases[key], bindings[key]
    gate, _, gate_job = check_job('gate')
    reported = receipts.read(folder / 'hip0')['product']
    baseline = (gate / 'gate/s000.stdout').read_bytes()
    require(receipts.stamp(gate_job['end']) <= receipts.stamp(proof['start']) and
            command['previous']['gate'] == sha(encode(audit('gate'))), 'gate not reproduced')
    refused = receipts.read(folder / 'failures.json')
    previous = proof['start']
    processes, counts = {}, {}
    for group, metrics in PAIRS:
        if group in refused:
            continue
        path = folder / group / phase / key
        job, digest = receipts.receipt(folder / group, key, phase, pilot['jobs'][0]['stdin'][phase].encode(), metrics)
        require(receipts.stamp(previous) <= receipts.stamp(job['start']) < receipts.stamp(job['end']) <=
                receipts.stamp(proof['end']), 'probe boundary')
        previous = job['end']
        processes[group] = digest
        raw = path.with_suffix('.stdout').read_bytes()
        require(raw.partition(b'SAMPLE ')[0] == baseline[:-4], 'different gate')
        wire.replay(case, packet, wire.receive(case, packet, phase, view(raw, gpu, reported), b''))
        messages = path.with_suffix('.stderr').read_text().splitlines()
        files = {f'{group}/{phase}/{key}/run_{name}.csv' for name in w_counters.TABLES}
        opened = [re.fullmatch(r'E\d{8} [\d:.]+ \d+ output_stream\.cpp:111\] Opened result file: '
                               r'/\S+/pt-data/codex-burst12/jobs/r12-probe/(\S+)', line) for line in messages]
        require(len(opened) == len(files) and all(opened) and {line[1] for line in opened} == files, 'diagnostics')
        rows = w_counters.joined(path, job, reader, folder)
        w_counters.packets(case, phase, rows)
        counts.update(event_counts(rows, metrics, case['grid'] * case['threads'] // 32))
    return dict(binding=gpu, proof=proof, process_sha256=processes, refused=refused, events=counts,
                positive_control=counts.get('SQ_WAVES', {}).get('exact') == 760,
                scope='s000, all 760 GEMM launches per pair; viability only, no attribution or timing')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('gate', 'probe', 'timed'))
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.check:
        output = viability() if args.action == 'probe' else audit(args.action)
    else:
        output = plan(args.action)
    sys.stdout.buffer.write(encode(output))
