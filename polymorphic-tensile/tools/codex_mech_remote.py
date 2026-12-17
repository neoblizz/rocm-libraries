#!/usr/bin/env python3
"""Usage: python3 codex_mech_remote.py build|gate|measure (MI300X); check DIR (CPU).

Stage this file, codex_mech_trace.cpp and the pinned bench/remote/fe2_run.py
in a private directory. No discovery or tuning. Submit via the scheduler where present.
"""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
if (HERE.parent / 'bench/remote/fe2_run.py').is_file():
    sys.path.insert(0, str(HERE.parent / 'bench/remote'))
import fe2_run as bench

BUILT = Path.home() / 'pt-fe3/build-gfx942'
LIB = BUILT / 'Tensile/library/gfx942'
EXEC = BUILT / 'clients/hipblaslt-bench'
OBJECT = 'TensileLibrary_F8NH_F8NH_HA_Bias_SAB_SCD_SAV_UA_Type_F8NF8N_HPA_Contraction_l_Ailk_Bjlk_Cijk_Dijk_gfx942'
FILES = {
    'clients/hipblaslt-bench': 'f35e9102abdd5f4ceab0ddb5cf4a85c5f3626643e074683c986361a63ef1bbcf',
    'library/libhipblaslt.so': '2577e057961c6c44cc123f0ffba6f2b3491e85e099fcca078719d2a396089bbe',
    'tensilelite/libtensilelite-host.so': 'f12b705082f2704a2f9d6b3d03df11c47c4cb864c958c03288bc37f319d7cbaa',
    'Tensile/library/gfx942/' + OBJECT + '.co': '680981e2addfbe01135470a87c1b7ad4a87d3ffb094a9674921a7a78eab644e0',
    'Tensile/library/gfx942/' + OBJECT + '.dat.zlib': 'ad9a9a463294e897c93f40ea47faae91a8c0c43f023c454b4f13ac080a7aca9a',
}
RUNNER = '5a504a459005a4d895e54b514309cf0470567ca48a9048b9c89a67821aba7b76'
PINS = {
    'inc': (32, '0uR2vufj0wCw', '0025038ed9871fab6ad5d2ec1d895611bde41a364c6f1832438425d74ade8dd9',
            '24920db4eb6e2c75614bc2a78d2ccd63b20b4936ab07dcbf22a7037e964a875b'),
    'sk3': (33, '0ubQaPmjDYJQ', 'fb202854847996714d366e383550f73b2bc97218b906f2c973bbffc0cadbc9aa',
            'b2a936afe907b76e6f6624f0ee13d77a017217262877674e1688752f4085939c'),
}
SIZES = {'W': 19456, 'S': 9728}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':'))


def decode(line):
    value = json.loads(line)
    require(encode(value) == line, 'duplicate keys, nonfinite or noncanonical JSON')
    return value


def slots(validate):
    if validate:
        for cell in SIZES:
            for arm in PINS:
                yield [cell, arm, -1, -1]
    else:
        for block in range(7):
            for cell in (('W', 'S') if block % 2 == 0 else ('S', 'W')):
                for pos in range(4):
                    arm = 'sk3' if (pos in (1, 2)) != bool(block % 2) else 'inc'
                    yield [cell, arm, block, pos]


def command(slot):
    cell, arm, block, _ = slot
    base = (f'-m 16 -n {SIZES[cell]} -k 4352 --batch_count 1 --transA N --transB T '
            '--a_type f8_fnuz_r --b_type f16_r --c_type f8_fnuz_r --d_type f8_fnuz_r '
            '--compute_type f32_r --compute_input_typeA f16_r --compute_input_typeB f16_r '
            '--rotating 512 --workspace 134217728 --algo_method index '
            f'--solution_index {PINS[arm][0]} --print_kernel_info')
    return (base + (' -i 1 -j 0 --verify_strict' if block == -1 else ' -i 512 -j 32')).split()


def check(slot, record):
    cell, arm, block, _ = slot
    validation = block == -1
    require(set(record) == {'slot', 'command', 'rc', 'stdout', 'stderr', 'trace'}
            and encode(record['slot']) == encode(slot) and command(slot) == record['command']
            and encode(record['rc']) == '0', 'slot, rc or command')
    stdout, stderr, trace = (record[key] for key in ('stdout', 'stderr', 'trace'))
    require(isinstance(stdout, str) and isinstance(stderr, str), 'client text')
    listed, errors = bench.parse_listings_strict(stdout)
    require(not errors and len(listed) == 1, 'missing, duplicate or malformed identity')
    identity = listed[0]
    require((identity['index'], identity['uid'], sha(identity['name'].encode()), sha(identity['kernel'].encode()))
            == PINS[arm], 'wrong index, UID, solution or kernel')
    problem, missing = bench.problem_from_args(command(slot))
    require(not missing, 'problem fields')
    problem.update(bench.call_settings(command(slot)))
    latency, why = bench.check_call(0, stdout, identity, err=stderr, problem=problem, validate=validation)
    require(not why and latency and 0 < latency < float('inf'), 'client result: ' + why)
    tiles = SIZES[cell] // 64
    sk = arm == 'sk3'
    workers = 304 if sk else tiles
    split = sk and tiles < 304
    if sk and validation:
        summaries = re.split('(?=TensileLite::StreamK LAUNCH SUMMARY)', stderr)
        require(len(summaries) == 3 and not summaries[0].strip()
                and summaries[1].strip() == summaries[2].strip(), 'validation summaries differ')
        fields, issues = bench.parse_sk_summary_strict(summaries[1])
        require(not issues and not bench.summary_problems(fields), 'invalid launch summary')
        want = dict(n_summaries=1, kernel=identity['kernel'], selected='304', final='304',
                    requested='StaticGrid', effective='StaticGrid', strategy='StreamK', reduction='tree',
                    skSplit='1', tiles=str(tiles), skTiles=str(tiles), totalItems=str(tiles),
                    dpOnly='no', isDynamic='no', changedBy='none', partials='yes')
        require(all(fields.get(key) == value for key, value in want.items()), 'wrong SK path')
        expected = '1245184 (1.19 MiB)' if split else '0 (0 B)'
        require(all(fields[key] == expected for key in ('given', 'ideal', 'required'))
                and fields['allocated'] == ('yes' if split else 'no'), 'workspace bytes')
    else:
        require(not stderr.strip(), 'unexpected diagnostic')
    require(set(trace) == {'symbol', 'calls', 'runtime', 'driver', 'packet'}
            and trace['symbol'] == identity['kernel'] and trace['calls'] == (2 if validation else 544)
            and trace['runtime'] == trace['driver'] == 70226015
            and all(type(trace[key]) is int for key in ('calls', 'runtime', 'driver')), 'call stack/count')
    packet = trace['packet']
    require(isinstance(packet, list) and len(packet) == 15 and all(type(value) is int for value in packet),
            'malformed arguments')
    require(packet[:3] == [244 if sk else 204, workers, 1]
            and packet[4:9] == [workers, 16, SIZES[cell], 1, 4352], 'wrong grid or problem')
    require(packet[3] == (0x23200000 if sk else 0x23200001), 'incorrect split word')
    if sk:
        require(packet[9:13] == [272, 136 if split else 272, 304, tiles]
                and packet[13:] == [1, 1], 'wrong packed path')
    else:
        require(packet[9:] == [0] * 6, 'unexpected SK decomposition')
    return latency


def context():
    require(sha(Path(bench.__file__).read_bytes()) == RUNNER, 'runner changed')
    return dict(files=FILES, parser=RUNNER, observer=sha((HERE / 'codex_mech_trace.cpp').read_bytes()),
                driver=sha(Path(__file__).read_bytes()), gpu='gfx942', cu=304, clocks='observed, not pinned')


def idle():
    require(not list(Path('/sys/class/kfd/kfd/proc').iterdir()), 'KFD user present')
    stats = json.loads(subprocess.check_output(['/opt/rocm/bin/rocm-smi', '--showuse', '--showmemuse',
                                               '--showclocks', '--showproductname', '--json']))['card0']
    require(stats['Card Model'] == '0x74a9' and int(stats['GPU use (%)']) == 0
            and int(stats['GPU Memory Allocated (VRAM%)']) == 0, 'GPU busy or wrong board')
    return [int(re.fullmatch(r'\((\d+)Mhz\)', stats[key + ' clock speed:'])[1]) for key in ('sclk', 'mclk')]


def read(raw, gate=None):
    require(raw.endswith(b'\n'), 'unterminated run')
    head, *rows, end = [decode(line) for line in raw.decode('ascii').splitlines()]
    require(set(head) == {'context', 'gate', 'clocks', 'binary'} and head['context'] == context()
            and re.fullmatch('[0-9a-f]{64}', head['binary']), 'build context')
    require(set(end) == {'clocks', 'complete'} and end['complete'] is True, 'incomplete')
    for reading in (head, end):
        require(len(reading['clocks']) == 2 and all(type(val) is int and val > 0 for val in reading['clocks']),
                'invalid clocks')
    if gate is not None:
        read(gate)
        require(head['gate'] == sha(gate) and head['binary'] == json.loads(gate.splitlines()[0])['binary'],
                'wrong validation or binary')
    else:
        require(head['gate'] is None, 'unexpected gate')
    data = {cell: [[[], []] for _ in range(7)] for cell in SIZES}
    for slot, row in zip(slots(gate is None), rows, strict=True):
        latency = check(slot, row)
        if gate is not None:
            cell, arm, block, _ = slot
            data[cell][block][int(arm == 'sk3')].append(latency)
    return data


def run(validation):
    require(not shutil.which('srun') or os.environ.get('SLURM_JOB_ID'), 'allocate through scheduler first')
    env = dict(HOME=os.environ['HOME'], PATH='/opt/rocm/bin:/usr/bin:/bin', HIP_VISIBLE_DEVICES='0',
               LD_LIBRARY_PATH=f'{BUILT}/library:{BUILT}/tensilelite:/opt/rocm/lib',
               HIPBLASLT_TENSILE_LIBPATH=str(LIB), OPENBLAS_NUM_THREADS='4', OMP_NUM_THREADS='4')
    links = subprocess.check_output(['ldd', EXEC], text=True, env=env)
    for name, digest in FILES.items():
        require(sha((BUILT / name).read_bytes()) == digest, 'unrecognized binary')
        if name.endswith('.so'):
            require(f'=> {BUILT / name}.' in links, 'wrong host library')
    env['LD_PRELOAD'] = str(HERE / 'trace.so')
    gate = None if validation else (HERE / 'sk-gate.jsonl').read_bytes()
    binary = sha((HERE / 'trace.so').read_bytes())
    if gate:
        read(gate)
        require(json.loads(gate.splitlines()[0])['binary'] == binary, 'observer changed')
    if validation:
        env['TENSILE_DB'] = '0x200000'
    dest = HERE / ('sk-gate.jsonl' if validation else 'sk-measure.jsonl')
    with (Path.home() / '.pt-gfx942-service.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        clocks = idle()
        time.sleep(1)
        idle()
        with dest.open('x') as out:
            print(encode(dict(context=context(), gate=None if validation else sha(gate), clocks=clocks,
                              binary=binary)), file=out, flush=True)
            for number, slot in enumerate(slots(validation)):
                target = HERE / f'trace-{int(validation)}-{number}.json'
                require(not target.exists(), 'stale observer output')
                process = subprocess.run([EXEC, *command(slot)], env=dict(env, MECH_TRACE=str(target)),
                                         capture_output=True, text=True, timeout=180)
                item = dict(slot=slot, command=command(slot), rc=process.returncode, stdout=process.stdout,
                            stderr=process.stderr, trace=json.loads(target.read_text()) if target.exists() else None)
                print(encode(item), file=out, flush=True)
                if not validation or process.returncode:
                    check(slot, item)
                time.sleep(0.2)
                require(not list(Path('/sys/class/kfd/kfd/proc').iterdir()), 'KFD busy')
            time.sleep(1)
            print(encode(dict(clocks=idle(), complete=True)), file=out)
    read(dest.read_bytes(), gate)
    print(dest.name, sha(dest.read_bytes()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['build', 'gate', 'measure', 'check'])
    parser.add_argument('directory', type=Path, nargs='?', default=HERE)
    args = parser.parse_args()
    if args.action == 'build':
        subprocess.run(['/opt/rocm/bin/hipcc', '--offload-arch=gfx942', '-O2', '-fPIC', '-shared',
                        HERE / 'codex_mech_trace.cpp', '-ldl', '-o', HERE / 'trace.so'], check=True)
        print('observer', sha((HERE / 'trace.so').read_bytes()))
    elif args.action == 'check':
        read((args.directory / 'sk-measure.jsonl').read_bytes(), (args.directory / 'sk-gate.jsonl').read_bytes())
        print('validated 4 reference calls and 56 slots')
    else:
        run(args.action == 'gate')
