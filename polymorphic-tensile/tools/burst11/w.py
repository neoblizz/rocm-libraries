"""Usage: ptslurm submit gfx1201 TAG --freeze PLAN -- python3 -B ../../stage/w.py MODE (W2a)."""

import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time


CASES = ['s000', 's001', 's002', 's003']
MANIFEST = '21b9d9d319ae9472213427bd5d4ddf8dc86a0fb3e406f61a769f9f3e8ad794f7'
PHASES = dict(gate=['gate'], timed=['first', 'repeat'], counter=['counter_first', 'counter_repeat'])


def require(condition, message):
    if not condition:
        raise ValueError(message)


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_links(kit, build, sdk, env):
    links = subprocess.check_output(['ldd', '-r', './pt9events'], cwd=kit, env=env, text=True, stderr=subprocess.STDOUT)
    Path('links').write_text(links)
    require('not found' not in links and 'undefined symbol' not in links, 'missing dependency')
    for folder, library in [(build / 'library', 'libhipblaslt'), (build / 'tensilelite', 'libtensilelite-host'),
                            (sdk / 'lib', 'libamdhip64')]:
        pattern = rf'^\s*{library}\.so[.\d]* => (\S+) '
        matches = re.findall(pattern, links, re.M)
        require(len(matches) == 1 and Path(matches[0]).samefile(folder / (library + '.so')), 'wrong ' + library)


def clock_sample(bus):
    root = Path('/sys/bus/pci/devices') / bus
    values = {'time': utc()}
    for clock in ('sclk', 'mclk'):
        try:
            text = (root / ('pp_dpm_' + clock)).read_text()
        except OSError:
            continue
        current = re.findall(r'\b([0-9]+)mhz\s+\*', text, re.I)
        if len(current) == 1:
            values[clock + '_mhz'] = int(current[0])
    return values


def launch(kit, case, phase, metrics, env, bus):
    path = Path.cwd() / phase / case
    payload = kit / f'{case}.{phase}'
    args = ['./pt9events', *(kit / (case + '.argv')).read_text().splitlines()]
    if metrics:
        path.mkdir()
        args = ['rocprofv3', '--pmc', *metrics, '--hip-trace', '--kernel-trace', '--mangled-kernels',
                '--log-level', 'error', '-f', 'csv', '-d', str(path), '-o', 'run', '--', *args]
    receipt = dict(case=case, phase=phase, start=utc(), stdin=sha(payload), metrics=metrics)
    with (payload.open('rb') as stream, path.with_suffix('.stdout').open('xb') as output,
          path.with_suffix('.stderr').open('xb') as diagnostic, path.with_suffix('.clocks').open('x') as samples):
        with subprocess.Popen(args, env=env, cwd=kit, stdin=stream, stdout=output, stderr=diagnostic) as probe:
            receipt['pid'] = probe.pid
            while probe.poll() is None:
                print(json.dumps(clock_sample(bus)), file=samples, flush=True)
                time.sleep(.2)
            receipt.update(end=utc(), returncode=probe.returncode)
    for table in path.glob('*.csv'):
        with table.open('rb') as raw, gzip.open(str(table) + '.gz', 'wb', compresslevel=1) as compressed:
            shutil.copyfileobj(raw, compressed)
        table.unlink()
    receipt['files'] = {str(item.relative_to(path.parent)): sha(item)
                        for item in [*path.parent.glob(case + '.*'), *path.rglob('*')] if item.is_file()}
    path.with_suffix('.json').write_text(json.dumps(receipt, sort_keys=True) + '\n')
    output = path.with_suffix('.stdout').read_bytes()
    require(not receipt['returncode'] and output.startswith(b'DEVICE gfx1201 32 70125424 70125424 ')
            and output.endswith(b'\nEND\n'), 'incomplete probe: ' + case)
    require(not metrics or (path / 'run_counter_collection.csv.gz').is_file(), 'missing counter collection')


def main(mode):
    require(os.environ['PT_CPU_ONLY'] == '0' and Path(os.environ['PT_JOB_DIR']) == Path.cwd(), 'allocation')
    base = Path.cwd().parents[1]
    kit, build = base / 'kit', base / 'build-gfx1201'
    plan = json.loads(Path('freeze.json').read_bytes())
    prior = json.loads(Path('prior.json').read_bytes())
    gpu, = plan['ordinals']
    kind = plan['kind']
    event, = Path('orchestration/ledger/ledger.jsonl').read_text().splitlines()
    start = json.loads(event)
    require(start['kind'] == kind + '-start' and start['sha256'] == prior['sha256'] == sha(Path('freeze.json'))
            and start['binding'] == plan['binding'] and plan['cases'] == CASES and start['gpu'] == gpu == '0'
            and plan['binding']['device'] == 'gfx1201', 'unregistered W run')
    metrics = plan['groups'][mode]
    require(bool(metrics) == (kind == 'counter') and (kind == 'counter' or mode == kind), 'phase')
    require(sha(kit / 'SHA256SUMS') == MANIFEST, 'changed W2 kit')
    subprocess.run(['sha256sum', '--quiet', '-c', 'SHA256SUMS'], check=True, cwd=kit)
    env = dict(os.environ, HIP_VISIBLE_DEVICES=gpu, PT_AXIS_LOCKED='1', HIPBLASLT_TENSILE_LIBPATH=str(kit / 'gfx1201'),
               LD_LIBRARY_PATH=f"{build}/library:{build}/tensilelite:{os.environ['LD_LIBRARY_PATH']}")
    for name in ('PT9_EVENTS', 'PT_W_COUNTERS', 'HSA_OVERRIDE_GFX_VERSION'):
        require(name not in env, 'unexpected ' + name)
    check_links(kit, build, Path(env['ROCM_PATH']), env)
    sdk = Path(env['ROCM_PATH'])
    artifacts = ['bin/rocprofv3', 'lib/librocprofiler-sdk.so', 'share/rocprofiler-sdk/counter_defs.yaml']
    Path('profile.json').write_text(json.dumps({name: sha(sdk / name) for name in artifacts}) + '\n')
    bus = json.loads(Path('hip' + gpu).read_text())['bus']
    require(hashlib.sha256(bus.encode()).hexdigest() == plan['binding']['devices'][gpu]['bus_sha256'], 'wrong bus')
    if kind == 'timed':
        env['PT9_EVENTS'] = '1'
    if kind == 'counter':
        env['PT_W_COUNTERS'] = '1'
    for phase in PHASES[kind]:
        Path(phase).mkdir()
        for case in CASES:
            launch(kit, case, phase, metrics, env, bus)
    print('completed', mode, *CASES)


if __name__ == '__main__':
    main(*sys.argv[1:])
