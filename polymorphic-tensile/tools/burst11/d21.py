"""Usage: ptslurm submit mi300x TAG --freeze PLAN -- python3 -B ../../stage/d21.py PANEL gate|aa|st."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from types import SimpleNamespace

from w import clock_sample, require, sha, utc


ABIS = dict(A='a', L3='abi1', L4='abi1', L5='abi2v', L6='abi2i', L7='abi2g')
CLONES = 8


def clone(command):
    fields = command.split()
    start = 9 if fields[4].isdigit() else 8
    middle = fields.index('T', start)
    require(fields[start - 1: start + 5] == ['2', 'S', '1', '0', '0', '3'] and fields[-1] == 'ST'
            and fields[middle + 1] == '1' and fields[middle + 5:middle + 7] == fields[start + 5:start + 7],
            'not incumbent S/T')
    return ' '.join([*fields[:middle], 'T', *fields[start + 1:middle], 'ST'])


def controls(data, gpus):
    from perfwave9.worker import partition

    jobs = {}
    for gpu, shard in partition(data['jobs'], gpus).items():
        candidates = [key for release in shard.values() for key in release]
        require(len(candidates) >= CLONES, 'short control shard')
        for key in sorted(candidates, key=lambda name: hashlib.sha256(('D21:' + name).encode()).digest())[:CLONES]:
            original = data['jobs'][key]
            jobs[key] = dict(original, forced_gpu=gpu, command=clone(original['command']))
    require(len(jobs) == len(gpus) * CLONES, 'duplicate control')
    return dict(jobs=jobs, replicate=sorted(jobs))


def batches(data, gpus, timed):
    from perfwave9 import worker

    for gpu, shard in worker.partition(data['jobs'], gpus).items():
        index = 0
        for repeat in ([False, True] if timed else [False]):
            if repeat:
                shard = worker.repeat_shard(shard, set(data['replicate']))
            for release, cases in sorted(shard.items()):
                size = 24 if timed else 16
                for offset in range(0, len(cases), size):
                    yield gpu, index, release, cases[offset:offset + size], repeat
                    index += 1


def schedule(data, gpus, timed):
    rows = list(batches(data, gpus, timed))
    return dict(batches=len(rows), sha256=hashlib.sha256(json.dumps(rows, separators=(',', ':')).encode()).hexdigest())


def bus_map(plan, directory):
    binding = plan['binding']
    omitted = binding.get('excluded', {})
    count = len(binding['devices']) + len(omitted)
    require(binding['device'] == 'mi300x' and binding['cu'] == 304 and binding['rocm'] == '7.1.0'
            and set(binding['devices']) | set(omitted) == set(map(str, range(count)))
            and plan['ordinals'] == sorted(binding['devices'], key=int), 'not a full MI300X binding')
    if 'd21b' in binding:
        require(1 <= count <= 8 and binding['node_sha256'] == binding['d21b']['node_sha256']
                and {card['smi'] for card in [*omitted.values(), *binding['devices'].values()]} == set(map(str, range(count))),
                'wrong D21c allocation')
        historical = binding['d21b']['smi0_bus_sha256']
        require(not historical or any(card['smi'] == '0' and card['bus_sha256'] == historical for card in omitted.values()),
                'wrong D21b exclusion')
    else:
        require(not omitted, 'unregistered device exclusion')
    result = {}
    for index in plan['ordinals']:
        actual = json.loads((directory / ('hip' + index)).read_bytes())
        card = binding['devices'][index]
        address = actual['bus']
        require(re.fullmatch(r'[a-f0-9]{4}:[a-f0-9]{2}:[a-f0-9]{2}\.\d', address)
                and hashlib.sha256(address.encode()).hexdigest() == card['bus_sha256'] and card['compute_mode'] == 'SPX'
                and all(card[key] == actual[key] for key in ('runtime', 'driver'))
                and address not in result.values(), 'HIP ordinal or PCI device drift')
        if 'pci' in card:
            pci = json.loads((directory / ('pci' + index + '.json')).read_bytes())
            rule = binding['d21b']
            require(dict(pci, global_pool_kib=201310208) == card['pci']
                    and [pci[key] for key in ('vendor', 'device', 'revision')] == ['0x1002', '0x74a1', '0x00']
                    and all(pci[key] == rule[key] for key in ('vendor', 'device', 'revision'))
                    and card['power_cap_w'] == 750 and card['memory_mode'] == 'NPS1' and card['sku'] == 'M3000100'
                    and card['runtime'] == 70125424 and 'product' not in card, 'D21b PCI admission drift')
        else:
            require('MI300X' in card['product'] and card.get('reported_product', card['product']) == actual['product'],
                    'HIP ordinal or PCI device drift')
        if 'reported_product' in card:
            pci = json.loads((directory / ('pci' + index + '.json')).read_bytes())
            rule = binding['d21b']
            require(actual['product'] in (rule['fallback'], rule['product']) and card['product'] == rule['product']
                    and dict(pci, global_pool_kib=rule['global_pool_kib']) == card['product_witness']
                    and all(pci[key] == rule[key] for key in ('vendor', 'device', 'revision')), 'PCI witness drift')
        result[int(index)] = address
    require(result, 'no assigned device')
    return result


def runtime(base, panel, data):
    host = base / 'build-gfx942'
    sdk = Path(os.environ['ROCM_PATH'])
    binary = base / 'd21' / ABIS[panel] / 'probe'
    inputs = base / 'd21/inputs'
    env = dict(PATH=f'{sdk}/bin:{sdk}/llvm/bin:/usr/bin:/bin', HOME=str(Path.home()), LC_ALL='C', ROCM_PATH=str(sdk),
               LD_LIBRARY_PATH=f'{host}/library:{host}/tensilelite:{sdk}/lib:{sdk}/llvm/lib',
               OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', PT_PERFWAVE_INPUTS=str(inputs))
    links = subprocess.check_output(['ldd', '-r', binary], env=env, stderr=subprocess.STDOUT, text=True)
    Path('links').write_text(links)
    require(not re.search(r'not found|undefined symbol', links), 'link failure')
    paths = [Path(item).resolve() for item in re.findall(r' => (\S+) \(0x', links)]
    for library in [host / 'library/libhipblaslt.so', host / 'tensilelite/libtensilelite-host.so', sdk / 'lib/libamdhip64.so']:
        require(paths.count(library.resolve()) == 1, 'wrong library')
    for release, images in data['build']['releases'].items():
        folder = inputs / release
        require({path.name: sha(path) for path in folder.iterdir()} == images, 'device drift: ' + release)
    return env, binary


def run_set(folder, data, env, binary, buses, timed):
    from perfwave9 import worker

    folder.mkdir()
    gpus = sorted(buses)
    args = SimpleNamespace(gpus=gpus, lane='d21', mode='replication', timed=timed, folder=folder)

    def run_gpu(gpu):
        local = dict(env, PT_GPU=str(gpu), HIP_VISIBLE_DEVICES=str(gpu), PT_PERFWAVE_BUS=buses[gpu])
        if timed:
            worker.dispatch(args, data, local, binary, gpu, repeat=True)
        else:
            shard = worker.partition(data['jobs'], gpus)[gpu]
            index = 0
            for release, cases in sorted(shard.items()):
                for offset in range(0, len(cases), 16):
                    rest = worker.batch(args, local, binary, data['jobs'], gpu, release, cases[offset:offset + 16],
                                        index, blind=True)
                    require(not rest and not json.loads((folder / f'gpu{gpu}-{index:04}.json').read_bytes())['returncode'],
                            'probe refusal')
                    index += 1
            worker.write(folder / f'exit{gpu}.json', dict(gpu=gpu, batches=index, kfd_idle=True))

    with ThreadPoolExecutor(max_workers=len(gpus)) as executor, (folder / 'clocks.jsonl').open('x') as samples:
        futures = [executor.submit(run_gpu, gpu) for gpu in gpus]
        if timed:
            worker.write(folder / 'release.json', dict(released=utc()))
        while not all(task.done() for task in futures):
            print(json.dumps({gpu: clock_sample(bus) for gpu, bus in buses.items()}), file=samples, flush=True)
            time.sleep(.5)
        for task in futures:
            task.result()
    for gpu, index, release, cases, repeat in batches(data, gpus, timed):
        batch = json.loads((folder / f'gpu{gpu}-{index:04}.json').read_bytes())
        require(not batch['returncode'] and batch['cases'] == batch['completed'] == cases
                and batch['release'] == release and batch['replicate'] == repeat, 'batch refusal')


def main(panel, action):
    require(os.environ['PT_CPU_ONLY'] == '0' and Path(os.environ['PT_JOB_DIR']) == Path.cwd(), 'allocation')
    base = Path.cwd().parents[1]
    sys.path.insert(0, str(base / 'd21/tools'))
    plan = json.loads(Path('freeze.json').read_bytes())
    prior = json.loads(Path('prior.json').read_bytes())
    event, = Path('orchestration/ledger/ledger.jsonl').read_bytes().splitlines()
    start = json.loads(event)
    timed = action != 'gate'
    require(action in ('gate', 'aa', 'st') and plan['panel'] == panel and plan['action'] == action
            and start['kind'] == ('timed-start' if timed else 'gate-start') and start['binding'] == plan['binding']
            and start['gpu'] == ','.join(plan['ordinals']) and start['sha256'] == prior['sha256'] == sha(Path('freeze.json'))
            and start['job'] == os.environ['SLURM_JOB_ID'] and start['tag'] == Path.cwd().name, 'job mismatch')
    buses = bus_map(plan, Path.cwd())
    gpus = sorted(buses)
    data = json.loads((base / f'd21/panels/{panel}.json').read_bytes())
    env, binary = runtime(base, panel, data)
    if timed:
        require(os.environ['PT_PERFWAVE_FROZEN'] == prior['sha256'], 'missing timed-start')
        env['PT_PERFWAVE_FROZEN'] = prior['sha256']
    sets = {'aa': controls(data, gpus), 'st': data}
    require({key: job['forced_gpu'] for key, job in sets['aa']['jobs'].items()} == plan['controls'], 'control drift')
    for key in (['aa', 'st'] if not timed else [action]):
        require(schedule(sets[key], gpus, timed) == plan['schedule'][action][key], 'batch drift')
        run_set(Path(key), sets[key], env, binary, buses, timed)


if __name__ == '__main__':
    main(*sys.argv[1:])
