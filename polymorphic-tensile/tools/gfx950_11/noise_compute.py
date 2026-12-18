#!/usr/bin/env python3
"""Usage: python3 -B noise_compute.py admit (only via noise.sh, inside a one-GPU Slurm allocation)."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


TAG = 'noise-01'
COMMAND = ['python3', '-B', 'noise_compute.py', 'run']
PASSES = ('gate', 'first', 'repeat')
HEAP_KIB = 301973504
WITNESS = dict(vendor='0x1002', device='0x75a3', global_pool_kib=HEAP_KIB, vram_gib=288)


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(name):
    return json.loads(Path(name).read_bytes())


def write(name, value):
    with Path(name).open('x') as output:
        print(json.dumps(value, sort_keys=True), file=output)


def heap(info):
    agent, = [chunk for chunk in re.split(r'^\s*Agent\s+\d+\s*$', info, flags=re.M)
              if re.search(r'^\s*Name:\s*gfx950\s*$', chunk, re.M)]
    size, = re.findall(r'Segment:\s+GLOBAL; FLAGS: COARSE GRAINED\s+Size:\s+(\d+)\(', agent)
    return int(size)


def witnessed(fields):
    total = fields.get('vram_bytes')
    return (all(fields.get(key) == WITNESS[key] for key in ('vendor', 'device', 'global_pool_kib'))
            and bool(re.fullmatch(r'0x[0-9a-f]{2}', fields.get('revision', '')))
            and type(total) is int and total % 2**20 == 0 and HEAP_KIB * 1024 <= total <= WITNESS['vram_gib'] * 2**30)


def binding(public):
    return dict(arch='gfx950', devices={'0': public['binding']}, witness=WITNESS)


def passes(order):
    for step in PASSES:
        for case in order:
            for pair in (('st',) if step == 'gate' else ('aa', 'st')):
                yield step, case, pair


def admit(root, worker, plan):
    import gate
    import inventory
    import witness

    public = read('inventory.json')
    check(plan['binding'] == binding(public) and worker.digest(Path('inventory.py')) == public['inventory_sha256']
          and worker.digest(Path(worker.__file__)) == public['worker_sha256'], 'Q1 inputs')
    check(inventory.sha(os.environ['SLURMD_NODENAME']) == public['binding']['node_sha256'], 'node')
    previous = root / 'inventory/receipt.json'
    check(worker.digest(previous) == public['raw_sha256'], 'inventory')
    grad = root / 'jobs/build-03'
    plain = root / 'jobs/ga4-01'
    gate.verify_objects(worker, read('build.json'), root, grad)
    gate.verify_tables(worker, read('ga4-build.json'), plain)
    gate.verify_libraries(worker, read('ga4-build.json'), root, Path('./sk-probe').resolve())
    actual = inventory.observe(worker)
    write('hardware.json', actual)
    gate.match(read(previous), actual)
    address = read('hip')['bus'].lower()
    fields = witness.pci_fields(address)
    fields['global_pool_kib'] = heap(Path('info').read_text())
    write('witness.json', fields)
    check(inventory.sha(address) == public['binding']['bus_sha256'] and witnessed(fields), 'hardware witness')
    os.environ.update(PT_GPU='0', PT_PERFWAVE_BUS=address)
    record = dict(id=os.environ['SLURM_JOB_ID'], cpu_only=False, cards=actual['cards'],
                  binding=binding(public), worker=actual['worker_sha256'])
    return worker.execute(record, TAG, COMMAND)


def sample(worker, stem, hardware):
    use = worker.probe(stem + '.use', 'rocm-smi', '--showuse')
    pids = worker.probe(stem + '.pids', 'rocm-smi', '--showpidgpus')
    smi = worker.probe(stem + '.smi', 'rocm-smi', '--showproductname', '--showmaxpower', '-c')
    _, cards = worker.devices('', smi, Path('mode').read_text())
    device, = hardware['cards']
    check(worker.idle(use, pids, device) and list(cards) == [device], 'not idle or device changed')
    card = cards[device]
    check(all(card[key] == hardware['cards'][device][key] for key in ('sku', 'power_cap_w', 'compute_mode', 'memory_mode'))
          and all(card[key] > 0 for key in ('sclk_mhz', 'mclk_mhz')), 'cap or clock drift')
    return card


def validate(reader, text, command, timed):
    lines = iter(text.splitlines())
    reader.expect(lines, 'DEVICE gfx950 256 70226015 70226015 2400000')
    result = reader.validate(lines, {'command': command}, timed=timed)
    check(next(lines, None) is None, 'trailing probe output')
    return result


def run(root, worker, plan):
    import reader

    check(os.environ.get('PT_PERFWAVE_FROZEN') == worker.digest(Path('freeze.json')) and os.environ.get('PT_GPU') == '0'
          and os.environ.get('PT_PERFWAVE_BUS') == read('hip')['bus'].lower() and witnessed(read('witness.json')),
          'missing locked freeze')
    ledger = Path('orchestration/ledger/ledger.jsonl').read_text().splitlines()
    check(len(ledger) == 1 and json.loads(ledger[0])['kind'] == 'timed-start', 'missing PTQ start')
    hardware = read('hardware.json')
    binaries = {'ga4-01': Path('sk-probe').resolve(), 'build-03': root / 'jobs/build-03/probe'}
    hashes = {key: worker.digest(binary) for key, binary in binaries.items()}
    check(hashes['build-03'] == read('build.json')['objects']['probe'], 'different GradB binary')
    write('binaries.json', hashes)
    refused = {}
    for step, case, pair in passes(plan['order']):
        if case in refused:
            continue
        time.sleep(2)
        stem = f'{step}-{case}-{pair}'
        card = sample(worker, stem, hardware)
        trial = plan['cases'][case]
        release = trial['release']
        command = trial['commands']['gate' if step == 'gate' else pair]
        timed = step != 'gate'
        env = dict(os.environ, HIPBLASLT_TENSILE_LIBPATH=str(root / 'jobs' / release / 'tables'))
        if not timed:
            env.pop('PT_PERFWAVE_FROZEN')
        check(worker.digest(binaries[release]) == hashes[release], 'binary drift')
        started = worker.utc()
        result = subprocess.run([binaries[release], 'measure' if timed else 'gate'], input=(command + '\n').encode(),
                                env=env, capture_output=True, timeout=30)
        ended = worker.utc()
        streams = {}
        for suffix, data in [('out', result.stdout), ('err', result.stderr)]:
            path = Path(stem + '.' + suffix)
            path.write_bytes(data)
            streams[suffix] = worker.digest(path)
        if result.returncode or result.stderr:
            refused[case] = stem + ':process'
        else:
            try:
                decoded = validate(reader, result.stdout.decode(), command, timed)
                if decoded['failed'] or len(decoded['pairs']) != int(timed):
                    refused[case] = stem + ':gate'
            except (ValueError, StopIteration, IndexError, KeyError):
                refused[case] = stem + ':trace'
        write(stem + '.json', dict(started=started, ended=ended, card=card, streams=streams,
                                   returncode=result.returncode, refusal=refused.get(case)))
    time.sleep(2)
    write('complete.json', dict(refused=refused, final=sample(worker, 'end', hardware)))
    return 0


def main():
    root = Path.home() / 'pt-data/codex-gfx950-11'
    check(Path.cwd() == root / 'jobs' / TAG and os.environ.get('PT_CPU_ONLY') == '0'
          and os.environ.get('SLURM_JOB_NAME') == 'pt-p5-noise' and os.environ.get('SLURM_JOB_GPUS', '').isdigit()
          and os.environ.get('SLURM_JOB_ID', '').isdigit(), 'outside allocation')
    import slurm_worker as worker

    plan = read('freeze.json')
    check(worker.digest(Path('freeze.json')) == read('prior.json')['sha256'] and plan['kind'] == 'timed'
          and plan['commands'] == {TAG: COMMAND}, 'unregistered command')
    action, = sys.argv[1:]
    if action == 'admit':
        return admit(root, worker, plan)
    check(action == 'run', 'unexpected mode')
    return run(root, worker, plan)


if __name__ == '__main__':
    sys.exit(main())
