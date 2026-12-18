"""Usage: ptslurm submit gfx1201 TAG --freeze PLAN -- python3 -B ../../stage/w_panel.py PHASE CHUNK."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from w import MANIFEST, check_links, launch, require, sha


JOBS = '24f6eff676a117a4e94468bcfb1802c52ed452ad5b40af0b2dc771d562bb995a'
NODE = 'ff8907d5507ee983d3998309e3af51e8e2ec914a163e4aefc046703344653970'
PHASES = {'gate': ('gate',), 'timed': ('first', 'repeat')}
SIZE = 96
CHUNK = 24


def read(path):
    return json.loads(path.read_bytes())


def jobs_digest(jobs):
    compact = json.dumps(jobs, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n'
    return hashlib.sha256(compact.encode()).hexdigest()


def chunks(cases, kind, panel=None):
    require(panel in (None, 'w', 'v', 'v2'), 'unknown replication')
    size = len(cases)
    chunk = 48 if panel else CHUNK
    prefix = 'r12-' + panel if panel else 'wh'
    require((0 < size <= 48 if panel in ('v', 'v2') else size == SIZE) and size == len(set(cases))
            and all(re.fullmatch('w11-[a-f0-9]{16}', case) for case in cases),
            'wrong W roster')
    for phase in PHASES[kind]:
        for start in range(0, size, chunk):
            number = f'{start // chunk + 1:02d}'
            tag = f'{prefix}-{phase}-{number}'
            script = 'v_panel.py' if panel == 'v2' else 'w_panel.py'
            command = ['python3', '-B', '../../stage/' + script, phase, number]
            yield tag, command, cases[start:start + chunk]


def barrier(folder, earlier, frozen):
    for tag in earlier:
        job = folder / tag
        require((job / 'result').read_text() == '0\n' and sha(job / 'freeze.json') == frozen and
                read(job / 'receipt.json')['returncode'] == 0, 'missing or different earlier W chunk: ' + tag)


def main(phase, number):
    here = Path.cwd()
    base = here.parents[1]
    require(os.environ['PT_CPU_ONLY'] == '0' and Path(os.environ['PT_JOB_DIR']) == here, 'not a GPU allocation')
    plan, prior = read(here / 'freeze.json'), read(here / 'prior.json')
    event, = Path('orchestration/ledger/ledger.jsonl').read_text().splitlines()
    start = json.loads(event)
    kind = plan['kind']
    binding = plan['binding']
    panel = plan.get('replication')
    if panel:
        card = binding['devices']['0']
        require(binding['device'] == 'gfx1201' and binding['cu'] == 64 and card['power_cap_w'] == 304 and
                card['pci']['device'] == '0x7550' and card['pci']['revision'] == '0xc0' and
                binding['node_sha256'] == read(base / 'jobs/r12-timed/receipt.json')['binding']['node_sha256']
                and binding == read(base / 'jobs/r12-timed/receipt.json')['binding'], 'not the qualified device')
    else:
        require(binding['node_sha256'] == NODE, 'original W node')
    prefix = 'r12-' + panel if panel else 'wh'
    require(plan['ordinals'] == ['0'] and start['kind'] == kind + '-start' and start['gpu'] == '0' and
            start['sha256'] == prior['sha256'] == sha(here / 'freeze.json') and binding == start['binding'] and
            start['tag'] == here.name == f'{prefix}-{phase}-{number}', 'wrong W job')
    if kind == 'timed':
        require(os.environ['PT_PERFWAVE_FROZEN'] == prior['sha256'] and plan['forecast'] and plan['release']
                and plan['gates_sha256'], 'missing timed release')
    native = panel in ('v', 'v2')
    roster = read(base / ('stage/v-jobs.json' if native else 'stage/w-jobs.json'))
    require(jobs_digest(roster) == plan['jobs_sha256'] and (native or plan['jobs_sha256'] == JOBS),
            'changed job list')
    indexed = {job['id']: job for job in roster}
    require(list(indexed) == plan['cases'], 'W case order')
    batches = list(chunks(plan['cases'], kind, panel))
    require(plan['commands'] == {tag: command for tag, command, _ in batches}, 'wrong W schedule')
    tags = [tag for tag, _, _ in batches]
    current = tags.index(here.name)
    barrier(here.parent, tags[:current], prior['sha256'])
    kit, build = base / 'kit', base / 'build-gfx1201'
    require(sha(kit / 'SHA256SUMS') == MANIFEST, 'not the qualified kit')
    subprocess.run(['sha256sum', '--quiet', '-c', 'SHA256SUMS'], check=True, cwd=kit)
    env = dict(os.environ, HIP_VISIBLE_DEVICES='0', PT_AXIS_LOCKED='1', HIPBLASLT_TENSILE_LIBPATH=str(kit / 'gfx1201'),
               LD_LIBRARY_PATH=f"{build}/library:{build}/tensilelite:{os.environ['LD_LIBRARY_PATH']}")
    for name in ('PT9_EVENTS', 'PT_W_COUNTERS', 'HSA_OVERRIDE_GFX_VERSION'):
        require(name not in env, 'unexpected ' + name)
    check_links(kit, build, Path(env['ROCM_PATH']), env)
    bus = read(here / 'hip0')['bus']
    require(hashlib.sha256(bus.encode()).hexdigest() == binding['devices']['0']['bus_sha256'], 'wrong PCI bus')
    if kind == 'timed':
        env['PT9_EVENTS'] = '1'
    Path(phase).mkdir()
    with TemporaryDirectory(dir=base) as directory:
        work = Path(directory)
        variant = 'variant2' if panel == 'v2' else 'variant'
        (work / 'pt9events').symlink_to(base / variant / 'pt9events' if native else kit / 'pt9events')
        for image in {row['image'] for row in roster if not native}:
            name = image + '.hsaco'
            require(plan['files']['w-images/' + name] == image, 'image not frozen')
            (work / name).symlink_to(base / 'w-images' / name)
        for case in batches[current][2]:
            job = indexed[case]
            (work / (case + '.argv')).write_text('\n'.join(job['argv']) + '\n')
            (work / (case + '.' + phase)).write_bytes(job['stdin'][phase].encode())
            launch(work, case, phase, [], env, bus)


if __name__ == '__main__':
    main(*sys.argv[1:])
