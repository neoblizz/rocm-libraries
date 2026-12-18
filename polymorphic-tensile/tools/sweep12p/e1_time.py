"""Usage: ptpool.sh run 0 python3 -B e1_time.py FIRST STOP (sealed E1, pool only)."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from e1_pool import CLIENT, DATA, EXPECTED, digest, environment, library, links


def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def inputs():
    freeze = Path('e1-freeze.json')
    proof = json.loads(Path('e1-witness.json').read_bytes())
    assert digest(freeze) == proof['sha256']
    seal = json.loads(freeze.read_bytes())
    assert all(digest(Path(name)) == value for name, value in seal['sources'].items())
    assert all(digest(file) == value == seal['binaries'][file.name] for file, value in EXPECTED.items())
    assert digest(Path('e1.json')) == seal['payload'] and digest(Path('gate/audit.jsonl')) == seal['gate_sha256']
    assert os.environ['PT_GPU'] == os.environ['HIP_VISIBLE_DEVICES'] == '0' and not os.getenv('LD_PRELOAD')
    assert time.time() >= datetime.fromisoformat(proof['publication']['pushed']).timestamp() + 60
    for device in seal['pci']:
        folder = Path('/sys/bus/pci/devices') / device['bus']
        assert [(folder / name).read_text().strip() for name in ('vendor', 'device', 'revision')] == device['ids']
    assert Path('/opt/rocm/.info/version').read_text().strip() == seal['rocm']
    assert digest(Path('capture.so')) == seal['tracer']
    jobs = json.loads(Path('e1.json').read_bytes())
    links(jobs[0])
    return seal, jobs


def capture(first, stop):
    start = time.monotonic()
    seal, jobs = inputs()
    root = Path('timed')
    for index in range(first, stop):
        if (Path.home() / 'pt-locks/pool/HOLD').exists() or time.monotonic() - start > 184:
            break
        assert shutil.disk_usage(DATA).free >= 4 * (1 << 30)
        job = jobs[index]
        case = seal['rows'][index]
        assert case['case'] == job['case'] and case['flags'] == job['flags']
        record = dict(index=index, case=job['case'], admitted=case['admitted'], slots=[], start=now())
        if case['admitted']:
            env = environment(job)
            assert library(job).is_dir()
            for slot, arm in enumerate(''.join(seal['order'])):
                file = root / f'{index:03}-{slot}-{arm}.log'
                begin = now()
                with file.open('xb') as output:
                    try:
                        code = subprocess.run([CLIENT, *case['flags'][arm], *seal['flags']], env=env,
                                              stdout=output, stderr=subprocess.STDOUT, timeout=10).returncode
                    except subprocess.TimeoutExpired:
                        code = 124
                record['slots'].append(dict(arm=arm, start=begin, end=now(), code=code, sha256=digest(file)))
                if code:
                    break
        record['end'] = now()
        with (root / 'time.jsonl').open('a') as output:
            print(json.dumps(record, sort_keys=True), file=output)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    os.umask(0o077)
    capture(int(sys.argv[1]), int(sys.argv[2]))
