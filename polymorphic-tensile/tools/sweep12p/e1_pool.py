"""Usage: python3 -B e1_pool.py verify | probe CASE_INDEX ARM TAG (under ptpool)."""

from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import struct
import sys
import time
import shutil


DATA = Path.home() / 'pt-data'
CLIENT = DATA / 'codex-splitx/build-gfx942/clients/hipblaslt-bench'
HOST = DATA / 'codex-detaxis/host/build-gfx942'
LIB = HOST / 'library/libhipblaslt.so'
CORE = HOST / 'tensilelite/libtensilelite-host.so'
EXPECTED = {CLIENT: 'e1e9e2de3d699477ebfa947088b7e94cfbe57130fe0550a2413514ef7a76ff16',
            LIB: '1d7e95282c5f766d8d5491594f7683902d4d73bb428496ef4730de174a16e78b',
            CORE: '8ce886660e7b4cb59f33392a1fde9107cbcb6fbd785c6ade2157d0afd0925d99'}


@lru_cache(maxsize=None)
def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def library(job):
    folder = DATA / job['directory'] / 'inputs' / job['release']
    assert digest(folder / job['main']) == job['image']
    assert all(digest(folder / name) == expected for name, expected in job['helpers'].items())
    return folder


def environment(job):
    return dict(os.environ, HIPBLASLT_TENSILE_LIBPATH=str(library(job)),
                LD_LIBRARY_PATH=f'{LIB.parent}:{CORE.parent}:/opt/rocm/lib', OMP_NUM_THREADS='1')


def links(job):
    linked = subprocess.check_output(['ldd', CLIENT], text=True, env=environment(job))
    assert 'not found' not in linked
    for file in (LIB, CORE):
        targets = [Path(line.split('=>')[1].split()[0]) for line in linked.splitlines()
                   if '=>' in line and line.strip().startswith(file.name + '.')]
        assert len(targets) == 1 and targets[0].samefile(file) and digest(targets[0]) == EXPECTED[file]


def probe(job, arm, tag):
    assert os.environ['PT_GPU'] == os.environ['HIP_VISIBLE_DEVICES']
    base = Path(tag)
    base.mkdir(exist_ok=True)
    file = base / f"{job['case']}-{arm}"
    count = sum(record[1] == arm for record in job['records'])
    assert count in (1, 2)
    env = dict(environment(job), LD_PRELOAD=str(Path('capture.so').resolve()),
               E1_CAPTURE=str(file.resolve()), E1_LIMIT=str(count))
    with file.with_suffix('.log').open('xb') as output:
        result = subprocess.run([CLIENT, *job['flags'][arm], '-i', '1', '-j', '2'], env=env,
                                timeout=20, stdout=output, stderr=subprocess.STDOUT)
    print(job['case'], arm, result.returncode, file.exists(), flush=True)
    return result.returncode == 76 and file.exists()


def witness(job, arm, tag):
    path = Path(tag) / f"{job['case']}-{arm}"
    records = [record for record in job['records'] if record[1] == arm]
    lines = path.read_text().splitlines()
    assert len(lines) == len(records)
    aliases, normalized = {}, []
    for stage, (line, expected) in enumerate(zip(lines, records, strict=True)):
        filename, name, shape, raw, workspace = line.split('\t')
        archive = Path(filename)
        assert archive.parent.resolve() == library(job).resolve()
        if stage:
            assert digest(archive) == job['helpers'][archive.name] and name == expected[8]
        else:
            assert digest(archive) == job['image'] and sha256(name.encode()).hexdigest() == expected[8]
        assert int(expected[4]) == stage and workspace == expected[5]
        width = int(expected[7])
        assert list(map(int, shape.split())) == [width * int(expected[6]), 1, 1, width, 1, 1, 0, 0]
        payload = bytearray.fromhex(raw)
        scales = [] if job['wire'] == 'x3f' else [7, 8] + ([9, 10] if job['scale_cd'] else [])
        split = (job['natural'] if arm == 'S' else job['parts']) > 1
        if stage:
            offsets = [(2 * index, key) for index, key in enumerate([3, 4, 3, 5, *scales])]
        else:
            offsets = [(8, 1), (10, 2), (18, 4 if split else 3), (20, 4 if split and job['ga'] == 2 else 3)]
            offsets += [(26 + 2 * index, key) for index, key in enumerate(scales)]
            offsets += [(28 + 2 * len(scales), 5)]
            if job['ga'] == 3:
                offsets += [(35 + 2 * len(scales), 3), (37 + 2 * len(scales), 6)]
        for offset, key in offsets:
            pointer, = struct.unpack_from('<Q', payload, 4 * offset)
            assert pointer and aliases.setdefault(key, pointer) == pointer
            struct.pack_into('<Q', payload, 4 * offset, key)
        assert len(set(aliases.values())) == len(aliases)
        assert payload.hex() == expected[9], 'kernarg'
        normalized.append(dict(image=digest(archive), symbol=sha256(name.encode()).hexdigest(),
                               launch=shape, workspace=int(workspace), args=sha256(payload).hexdigest()))
    return dict(stages=normalized, capture=digest(path))


def chunk(jobs, first, stop, tag):
    start = time.monotonic()
    for index in range(first, stop):
        if (Path.home() / 'pt-locks/pool/HOLD').exists() or time.monotonic() - start > 200:
            break
        assert shutil.disk_usage(DATA).free >= 4 * (1 << 30)
        job = jobs[index]
        for arm in 'ST':
            record = dict(case=job['case'], arm=arm, index=index, gpu=int(os.environ['PT_GPU']))
            try:
                if not probe(job, arm, tag):
                    raise ValueError('launch')
                record.update(witness(job, arm, tag))
            except (AssertionError, KeyError, ValueError, struct.error, subprocess.TimeoutExpired) as failure:
                record.update(refusal=type(failure).__name__, line=failure.__traceback__.tb_next.tb_lineno
                              if failure.__traceback__.tb_next else failure.__traceback__.tb_lineno)
            with (Path(tag) / 'audit.jsonl').open('a') as output:
                print(json.dumps(record, sort_keys=True), file=output)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    os.umask(0o077)
    assert all(digest(file) == expected for file, expected in EXPECTED.items())
    jobs = json.loads(Path('e1.json').read_bytes())
    if sys.argv[1] == 'verify':
        roots = {library(job) for job in jobs}
        print('pinned images', len(jobs), 'roots', len(roots), 'input', digest(Path('e1.json')))
        links(jobs[0])
        print('verified both resolved libraries')
    elif sys.argv[1] == 'probe':
        sys.exit(not probe(jobs[int(sys.argv[2])], sys.argv[3], sys.argv[4]))
    elif sys.argv[1] == 'chunk':
        chunk(jobs, int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
