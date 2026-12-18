#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.capture stage DIR | pilot|part01..part10 GPUS [locked]."""

import argparse
from datetime import datetime
import gzip
import os
from pathlib import Path
import shutil
import subprocess
import time
from types import SimpleNamespace

from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import worker
from perfwave9.worker import LEDGER, POOL, PTQ, digest, output, utc, write


DATA = Path.home() / 'pt-data/codex-add11'
PROGRAM = DATA / 'counter-v1'
TOOLS = ROOT / 'tools/add11'
OUT = ROOT / 'graph/add11'
FROZEN = ROOT / 'graph/edits/codex-add11-traffic-forecast.json'
SUPPLEMENT = OUT / 'traffic-ea.json'
ORIGINAL = 'e3ea9f4f04ec3a6029123b890d1e1e0904090a36'
JOBS = OUT / 'traffic-jobs.json'
RESULT = ROOT.parent / 'result'
HOLD = Path.home() / 'pt-locks/pool/HOLD'
PARTS = ['pilot', *(f'part{index:02d}' for index in range(1, 11))]
METRICS = ['SQ_WAVES_sum', 'TCP_TOTAL_READ_sum', 'TCP_TOTAL_WRITE_sum', 'TCP_TCC_READ_REQ_sum',
           'TCP_TCC_WRITE_REQ_sum', 'TCC_READ_sum', 'TCC_WRITE_sum']
EA = ['TCC_EA0_RDREQ_sum', 'TCC_EA0_WRREQ_sum']


def sources():
    paths = [POOL, PTQ, ROOT / 'tools/perfwave9/worker.py', ROOT / 'tools/graph_origami/evidence.py',
             *(TOOLS / filename for filename in ('build.sh', 'control.cpp', 'probe.patch', 'capture.py', 'traffic.py',
                                                 'transfer.sh'))]
    return {str(path.relative_to(ROOT)): digest(path) for path in paths}


def supplement():
    return dict(original=ORIGINAL, forecast_sha256=digest(FROZEN), jobs_sha256=digest(JOBS), staged=sources(),
                extra=EA, modes=PARTS[1:], evidence='notes/codex-add11.md:A5; one pass per body; no change to prices')


def stage(target):
    from perfwave9.stage import snapshot

    pin = git('rev-parse', 'HEAD')
    require(git('ls-remote', '--heads', 'origin', 'pt/codex-add11').split() == [pin, 'refs/heads/pt/codex-add11'],
            'not the published tip')
    output(PTQ, 'check-frozen', FROZEN)
    record = parse(verified(FROZEN, pin))
    output(PTQ, 'check-frozen', SUPPLEMENT)
    require(verified(FROZEN, ORIGINAL) and parse(verified(SUPPLEMENT, pin)) == supplement()
            and record['jobs_sha256'] == digest(JOBS), 'changed capture plan')
    snapshot(target, pin, [FROZEN, SUPPLEMENT, LEDGER.with_name('frozen.json'), JOBS,
                           *(ROOT / name for name in record['staged'])])
    print('snapshot', pin, digest(FROZEN))


def batches(predictions):
    ordered = sorted(predictions, key=lambda case: predictions[case]['hash'])
    first = {}
    for case in ordered:
        item = predictions[case]
        first.setdefault((item['panel'], item['ga'], item['batch'] > 1), case)
    pilot = list(first.values())
    rest = [case for case in ordered if case not in pilot]
    require(len(pilot) == 8 and len(rest) == 2640, 'incomplete exposure')
    return {'pilot': pilot, **{mode: rest[index::10] for index, mode in enumerate(PARTS[1:])}}


def inputs(mode):
    output(PTQ, 'check-frozen', FROZEN)
    output(PTQ, 'check-frozen', SUPPLEMENT)
    record = parse(FROZEN.read_bytes())
    extra = parse(SUPPLEMENT.read_bytes())
    require(extra == supplement() and mode in extra['modes'], 'instrumentation drift or repeated pilot')
    for name, expected in extra['staged'].items():
        worker.committed(ROOT / name)
        require(digest(ROOT / name) == expected, 'runner drift')
    for name, expected in record['binaries'].items():
        require(digest(PROGRAM / name) == expected, 'different instrumentation')
    worker.committed(JOBS)
    data = parse(JOBS.read_bytes())
    require(record['metrics'] == METRICS and record['jobs_sha256'] == digest(JOBS)
            and data['jobs'].keys() == record['predicted_delta'].keys(), 'capture roster drift')
    selected = batches(record['predicted_delta'])[mode]
    require(all(record['predicted_delta'][case]['chunk'] == mode for case in selected), 'chunk drift')
    data['jobs'] = {key: data['jobs'][key] for key in selected}
    data['plan_sha256'] = digest(JOBS)
    return data, datetime.fromisoformat(record['cutoff']).timestamp()


def collect(gpu, case, env, job=None):
    folder = RESULT / f'{gpu}-{case}'
    folder.mkdir()
    profiled = case != 'launch'
    command = ['/opt/rocm/bin/rocprofv3', '--pmc', *METRICS, *EA, '--mangled-kernels', '-f', 'csv',
               '-d', folder, '-o', 'run', '--'] if profiled else []
    payload = b''
    if job:
        command += [PROGRAM / 'probe', 'measure']
        env['HIPBLASLT_TENSILE_LIBPATH'] = str(PROGRAM / 'inputs' / job['release'])
        payload = (job['command'] + '\n').encode('ascii')
    else:
        command += [PROGRAM / 'control', case]
    start = utc()
    result = subprocess.run(command, input=payload, cwd=folder, env=env, capture_output=True, timeout=45)
    end = utc()
    (folder / 'stdout').write_bytes(result.stdout)
    (folder / 'stderr').write_bytes(result.stderr)
    table = folder / 'run_counter_collection.csv'
    if table.exists():
        with table.open('rb') as original, gzip.open(folder / 'pmc.gz', 'wb', compresslevel=1) as saved:
            shutil.copyfileobj(original, saved)
        table.unlink()
    hashes = {path.name: digest(path) for path in folder.iterdir() if path.is_file()}
    write(folder / 'receipt.json', dict(gpu=gpu, case=case, started=start, ended=end, status=result.returncode,
                                        input_sha256=sha(payload), hashes=hashes))
    require(result.returncode == 0 and ('pmc.gz' in hashes) == profiled and result.stdout.splitlines()[-1] ==
            (('END ' + case).encode() if job else b'END'), 'counter failure: ' + folder.name)


def locked(mode, gpus):
    gpu = int(os.environ['PT_GPU'])
    data, cutoff = inputs(mode)
    starts = [item for item in map(parse, LEDGER.read_bytes().splitlines())
              if item['kind'] == 'timed-start' and item['gpu'] == str(gpu)]
    require(gpu in gpus and os.environ['HIP_VISIBLE_DEVICES'] == str(gpu) and len(starts) == 1
            and starts[0]['commit'] == git('rev-parse', 'HEAD') and starts[0]['sha256'] == digest(FROZEN), 'ptq guard')
    cutoff = min(cutoff, datetime.fromisoformat(starts[0]['started']).timestamp() + 550)
    env, _ = worker.runtime(data['build'], PROGRAM)
    env.update(PT_GPU=str(gpu), HIP_VISIBLE_DEVICES=str(gpu), PT_PERFWAVE_BUS=worker.buses()[gpu],
               PT_PERFWAVE_FROZEN=digest(FROZEN))
    worker.empty(gpu)
    require(not HOLD.exists() and time.time() + 150 < cutoff, 'hold or cutoff')
    write(RESULT / f'ready{gpu}.json', dict(time=utc()))
    limit = time.time() + 60
    while not (RESULT / 'release.json').exists():
        require(time.time() < limit, 'release barrier')
        time.sleep(.1)
    collect(gpu, 'launch', env)
    collect(gpu, 'copy', env)
    shard = worker.partition(data['jobs'], gpus)[gpu]
    for release in sorted(shard):
        for case in shard[release]:
            require(time.time() + 50 < cutoff and not (RESULT / 'failed').exists(), 'cutoff or peer failure')
            collect(gpu, case, env, data['jobs'][case])
    write(RESULT / f'done{gpu}.json', dict(time=utc(), meta=worker.meta()))


def run(mode, gpus):
    require(not HOLD.exists() and not LEDGER.exists() and len(gpus) == len(set(gpus))
            and set(gpus) <= set(range(8)) and gpus, 'hold, stale stage or disallowed GPUs')
    data, cutoff = inputs(mode)
    require(time.time() + 180 < cutoff, 'cutoff')
    args = SimpleNamespace(gpus=gpus, folder=RESULT, timed=True, lane='add11', mode=mode)
    identity = dict(rocm=Path('/opt/rocm/.info/version').read_text().strip(), hold=False)
    worker.pool(args, data, FROZEN, ['-m', 'add11.capture', mode, ','.join(map(str, gpus)), 'locked'], identity,
                'add11-' + mode)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['stage', *PARTS])
    parser.add_argument('target')
    parser.add_argument('locked', nargs='?', choices=['locked'])
    args = parser.parse_args()
    if args.mode == 'stage':
        stage(Path(args.target))
    elif args.locked:
        try:
            locked(args.mode, list(map(int, args.target.split(','))))
        except Exception:
            (RESULT / 'failed').touch()
            raise
    else:
        run(args.mode, list(map(int, args.target.split(','))))
