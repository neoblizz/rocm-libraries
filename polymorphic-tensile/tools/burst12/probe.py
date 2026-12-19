"""Usage: ptslurm submit gfx1201 r12-probe --freeze PLAN -- python3 -B ../../stage/probe.py probe"""

import json
import os
from pathlib import Path
import subprocess
import sys
import time


PAIRS = [('waves', ['SQ_WAVES', 'SQ_INSTS_VALU']), ('vector', ['SQ_INSTS_WAVE32_VALU', 'SQ_BUSY_CYCLES']),
         ('ea', ['GL2C_EA_RDREQ', 'GL2C_EA_WRREQ']), ('cache', ['GL2C_HIT', 'GL2C_MISS']),
         ('tcp', ['TCP_REQ', 'TCP_REQ_MISS'])]


def execute():
    import w

    directory = Path.cwd()
    root = directory.parents[1]
    kit, build = root / 'kit', root / 'build-gfx1201'
    plan = json.loads(Path('freeze.json').read_bytes())
    event, = Path('orchestration/ledger/ledger.jsonl').read_text().splitlines()
    start = json.loads(event)
    w.require(sys.argv[1:] == ['probe'] and os.environ['PT_CPU_ONLY'] == '0' and directory.name == 'r12-probe'
              and start['kind'] == 'counter-start' and start['sha256'] == w.sha(Path('freeze.json'))
              and start['binding'] == plan['binding'] and start['gpu'] == '0' and plan['cases'] == ['s000']
              and plan['groups'] == dict(PAIRS) and w.sha(kit / 'SHA256SUMS') == w.MANIFEST, 'not C3')
    subprocess.run(['sha256sum', '--quiet', '-c', 'SHA256SUMS'], check=True, cwd=kit)
    env = dict(os.environ, HIP_VISIBLE_DEVICES='0', PT_AXIS_LOCKED='1', PT_W_COUNTERS='1',
               HIPBLASLT_TENSILE_LIBPATH=str(kit / 'gfx1201'),
               LD_LIBRARY_PATH=f"{build}/library:{build}/tensilelite:{os.environ['LD_LIBRARY_PATH']}")
    w.require(not {'PT9_EVENTS', 'HSA_OVERRIDE_GFX_VERSION'}.intersection(env), 'override')
    w.check_links(kit, build, Path(env['ROCM_PATH']), env)
    bus = json.loads(Path('hip0').read_text())['bus']
    w.require(w.hashlib.sha256(bus.encode()).hexdigest() == plan['binding']['devices']['0']['bus_sha256'], 'wrong bus')
    failures = []
    for group, metrics in PAIRS:
        folder = directory / group
        (folder / 'counter_first').mkdir(parents=True)
        os.chdir(folder)
        try:
            w.launch(kit, 's000', 'counter_first', metrics, env, bus)
        except ValueError:
            failures.append(group)
        finally:
            os.chdir(directory)
        time.sleep(2)
    Path('failures.json').write_text(json.dumps(failures) + '\n')


if __name__ == '__main__':
    execute()
