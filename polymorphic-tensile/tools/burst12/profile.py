"""Usage: python3 -B tools/burst12/profile.py plan|seal|check [TAG]; run only under ptslurm."""

import hashlib
import json
import math
import os
from pathlib import Path
from statistics import median, stdev
import subprocess
import sys


HERE = Path(__file__).resolve().parent
DATA = Path.home() / 'pt-data/codex-burst12'
PUBLIC = HERE.parents[1] / 'graph/burst12'
BUILD = 'm12-profile-build2'
INVENTORY = '01af2c2818f834563ced17e2189f45c9d6c7570bf612c56c1c9db1436508a275'
GRIDS = (16, 64, 128, 256)
TAGS = ('m12-profile', 'm12-profile-b', 'm12-profile-c')


def require(test, why):
    if not test:
        raise ValueError(why)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n'


def run():
    gpu = json.loads(Path('hip0').read_bytes())
    require(os.getenv('SLURM_JOB_NAME') in {'pt-' + tag for tag in TAGS}
            and os.getenv('PT_PERFWAVE_FROZEN') == sha(Path('freeze.json')) and 'HARNESS_DB' not in os.environ,
            'not the locked measurement')
    with Path('trace').open('xb') as log, Path('error').open('xb') as err:
        subprocess.run(['../' + BUILD + '/profile'], env=dict(os.environ, PT_PERFWAVE_BUS=gpu['bus']),
                       stdout=log, stderr=err, check=True)


def cpu(tag):
    folder = DATA / 'jobs' / tag / 'out'
    record = json.loads((folder / 'receipt.json').read_bytes())
    require(record['id'] == (folder / 'id').read_text().strip() == (folder / 'started').read_text().strip()
            == (folder.parent / 'id').read_text().strip() and (folder / 'result').read_text() == '0\n'
            and record['worker'] == sha(folder / 'worker.py')
            and record['node_sha256'] == hashlib.sha256((folder / 'node').read_bytes().strip()).hexdigest(), 'custody')
    return folder, record


def binding():
    folder, record = cpu('m12-list')
    require(sha(folder / 'receipt.json') == INVENTORY and record['idle'] and record['matches'] and record['pci_only'],
            'not 40619')
    actual = record['binding']
    card = actual['devices']['0']
    require(actual['rocm'] == '7.2.2' and card['runtime'] == 70253211 and card['power_cap_w'] == 1400
            and card['pci']['device'] == '0x75a3' and card['pci']['revision'] == '0x00'
            and card['bus_sha256'] == hashlib.sha256(json.loads((folder / 'hip0').read_bytes())['bus'].encode()).hexdigest()
            and dict(json.loads((folder / 'pci0.json').read_bytes()), global_pool_kib=301973504) == card['pci'], 'P5 pin')
    return actual


def plan():
    gpu = binding()
    folder, record = cpu(BUILD)
    require(record['cpu_only'] and not record['returncode'] and record['node_sha256'] == gpu['node_sha256'], 'build')
    files = {'stage/profile.py': sha(Path(__file__)), 'jobs/m12-list/receipt.json': INVENTORY}
    for line in (folder / 'artifacts.sha256').read_text().splitlines():
        digest, name = line.split()
        if name in ('../../stage/profile.sh', '../../stage/profile.cpp'):
            target, source = name[6:], HERE / Path(name).name
        else:
            require(name in {'profile', 'profile.hsaco', 'profile.isa', 'exposed.hpp'}, 'unexpected file')
            target, source = f'jobs/{BUILD}/{name}', folder / name
        require(digest == sha(source), 'build changed')
        files[target] = digest
    require(len(files) == 8 and all(op in (folder / 'profile.isa').read_text()
                                    for op in ('v_mfma_f32_16x16x16', 's_memtime', 's_memrealtime')), 'code proof')
    return dict(kind='timed', binding=gpu, ordinals=['0'], files=files, deadline='2026-12-18T15:00:00-08:00',
                worker_sha256=sha(HERE.parents[1] / 'orchestration/slurm_worker.py'),
                commands={tag: ['python3', '-B', '../../stage/profile.py', 'run'] for tag in TAGS},
                protocol='C13, C15: first actual dispatch only; b/c only on pre-payload hardware or idle refusal',
                launch=dict(groups=1, warm=8, hot=48), matrix=dict(groups=GRIDS, threads=256, loops=1024, warm=32),
                rotated_blocks=9, duplicates=2, predicted_AA_log=0, exposed=True, tariff=False)


def measure(text):
    head, gate, *rows, end = text.splitlines()
    fields = head.split()
    require(gate == 'GATES PASS' and end == 'END' and fields[:5] == ['DEVICE', 'gfx950', '256', '70253211', '70253211']
            and len(rows) == 72, 'device or output checks')
    clock, wall, active = map(int, fields[5:])
    require(min(clock, wall, active) > 0, 'missing geometry or clock')
    samples = {grid: [] for grid in GRIDS}
    for index, line in enumerate(rows):
        block, within = divmod(index, 8)
        step, copy = divmod(within, 2)
        groups = GRIDS[(block + step) % 4]
        label, first, size, window, cycles, ticks, us = line.split()
        require((label, int(first), int(size), int(window)) == ('STAMP', block, groups, copy)
                and min(int(cycles), int(ticks)) > 0 and math.isfinite(float(us)) and float(us) > 0, 'wrong stamp')
        samples[groups].append([int(cycles), int(ticks), float(us)])

    def paired(values):
        ratios = [math.log(second / first) for first, second in zip(values[::2], values[1::2], strict=True)]
        return dict(median=median(values), AA_log_median=median(ratios), AA_log_sd=stdev(ratios))

    def summarize(values):
        return dict(cycles_per_us=paired([cycles * wall / ticks / 1000 for cycles, ticks, _ in values]),
                    launch_us=paired([us for _, _, us in values]), sums_cycles_ticks_launch_us=values)

    return dict(wall_khz=wall, nominal_khz=clock, active_blocks=active,
                by_groups={groups: summarize(values) for groups, values in samples.items()})


def check(tag, reveal):
    sys.path.insert(0, str(HERE.parent / 'burst11'))
    import receipts
    require(tag in TAGS, 'unknown tag')
    for earlier in TAGS[:TAGS.index(tag)]:
        prior = DATA / 'jobs' / earlier / 'out'
        require((prior / 'receipt.json').is_file() and not (prior / 'orchestration/ledger/ledger.jsonl').exists()
                and not (prior / 'trace').exists(), 'earlier dispatch')
    folder, frozen, proof = receipts.checked_job(tag)
    require(frozen['binding'] == binding() and (folder / 'freeze.json').read_bytes() ==
            (PUBLIC / 'm12-profile.json').read_bytes() and not (folder / 'error').read_bytes(), 'profile plan')
    seal = dict(trace=sha(folder / 'trace'), proof=proof)
    if not reveal:
        return seal
    require(encode(seal).encode() == receipts.git('show', 'origin/pt/codex-burst12:polymorphic-tensile/graph/'
                                                 'burst12/profile-commitment.json'), 'unpublished seal')
    return dict(seal=seal, **measure((folder / 'trace').read_text()))


if __name__ == '__main__':
    action = sys.argv[1]
    if action == 'run':
        run()
    elif action == 'plan':
        sys.stdout.write(encode(plan()))
    else:
        require(action in ('check', 'seal'), 'bad mode')
        sys.stdout.write(encode(check(sys.argv[2] if len(sys.argv) == 3 else TAGS[0], action == 'check')))
