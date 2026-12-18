"""Usage: staged by bin/ptslurm as worker.py DEVICE TAG [CMD ...] on a compute node."""

import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def probe(name, *command, env=None):
    try:
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=45, env=env)
    except (OSError, subprocess.TimeoutExpired) as error:
        Path(name).write_text(type(error).__name__)
        return ''
    Path(name).write_bytes(result.stdout)
    return result.stdout.decode(errors='replace') if not result.returncode else ''


def idle(use, pids, allocated):
    loads = re.findall(r'GPU\[(\d+)\]\s*:\s*GPU use \(%\):\s*(\d+)', use)
    if not loads or len(dict(loads)) != len(loads) or set(dict(loads)) != set(allocated.split(',')):
        return False
    if any(load != '0' for _, load in loads) or re.search('error|failed|unable|denied', pids, re.I):
        return False
    owners = [line.strip() for line in pids.splitlines() if re.search(r'\bPID\s+\d|DRM device', line)]
    if 'No KFD PIDs currently running' in pids:
        return not owners
    return bool(owners) and all(re.fullmatch(r'PID \d+ is using 0 DRM device\(s\)', line) for line in owners)


def devices(info, smi, partitions):
    def field(text, pattern, convert=str):
        match = re.search(pattern, text, re.M | re.I)
        return convert(match.group(1)) if match else None

    result = []
    for agent in re.split(r'^\s*Agent\s+\d+\s*$', info, flags=re.M):
        arch = field(agent, r'^\s*Name:\s+(gfx[0-9a-f]+)\s*$')
        if arch:
            result.append(dict(arch=arch, product=field(agent, r'^\s*Marketing Name:\s+([^\n]+)'),
                               cu=field(agent, r'^\s*Compute Unit:\s+(\d+)', int),
                               max_mhz=field(agent, r'^\s*Max Clock Freq\. \(MHz\):\s+(\d+)', int)))
    cards = {}
    for gpu in sorted(set(re.findall(r'GPU\[(\d+)\]', smi)), key=int):
        pattern = rf'GPU\[{gpu}\]\s*:\s*'
        cards[gpu] = dict(sku=field(smi, pattern + r'Card SKU:\s*(\S+)'),
                          power_cap_w=field(smi, pattern + r'Max Graphics Package Power \(W\):\s*([\d.]+)', float),
                          compute_mode=field(partitions, pattern + r'Compute Partition:\s*([A-Z]+)'),
                          memory_mode=field(partitions, pattern + r'Memory Partition:\s*([A-Z0-9]+)'))
        for clock in ('sclk', 'mclk'):
            cards[gpu][clock + '_mhz'] = field(smi, pattern + clock + r' clock level:.*?\(([\d.]+)MHz\)', float)
    return result, cards


def hip_identity():
    import ctypes

    if os.getenv('PT_CPU_ONLY') != '0' or not os.environ.get('SLURM_JOB_NAME', '').startswith('pt-'):
        sys.exit('HIP inquiry outside allocation')
    library = ctypes.CDLL(os.environ['ROCM_PATH'] + '/lib/libamdhip64.so')

    def read(method, text=False):
        output = ctypes.create_string_buffer(256) if text else ctypes.c_int()
        args = (output, len(output), 0) if text else (ctypes.byref(output),)
        if getattr(library, method)(*args):
            sys.exit('HIP inquiry failed: ' + method)
        return output.value.decode().strip() if text else output.value

    if read('hipGetDeviceCount') != 1:
        sys.exit('expected one visible device')
    print(json.dumps(dict(bus=read('hipDeviceGetPCIBusId', True).lower(), product=read('hipDeviceGetName', True),
                          runtime=read('hipRuntimeGetVersion'), driver=read('hipDriverGetVersion'))))


def binding(record, bus, driver, identities):
    def require(condition, why):
        if not condition:
            raise ValueError('admission: ' + why)

    rdna = record['device'] == 'gfx1201'
    require(rdna or record['device'] == 'mi300x', 'inventory only')
    require(record['idle'] and record['matches'] and record['rocm'] == '7.1.0', 'idle, device or ROCm')
    cards, agents = record['cards'], record['agents']
    assigned = record['gpus'].split(',')
    require(assigned == list(map(str, range(len(assigned)))) and len(agents) == len(assigned) == len(identities)
            and set(cards) == set(assigned), 'incomplete or noncontiguous allocation')
    buses = re.findall(r'GPU\[(\d+)\]\s*:\s*PCI Bus:\s*([\da-f]{4}:[\da-f]{2}:[\da-f]{2}\.\d)\s*$', bus, re.I | re.M)
    indices = {address.lower(): gpu for gpu, address in buses}
    require(len(buses) == len(indices) == len(assigned) and set(indices.values()) == set(assigned)
            and set(indices) == {identity['bus'] for identity in identities}, 'PCI mapping')
    version = re.search(r'^Driver version:\s*(\S+)', driver, re.M)
    require(version and re.fullmatch('[0-9][0-9a-zA-Z.+_-]+', version[1]), 'driver report')
    maximum = agents[0]['max_mhz']
    require(maximum and maximum > 0 and all(agent['max_mhz'] == maximum and agent['cu'] == (64 if rdna else 304)
            and agent['arch'] == ('gfx1201' if rdna else 'gfx942') for agent in agents), 'arch, CU count or clock')
    result = dict(node_sha256=record['node_sha256'], device=record['device'], rocm=record['rocm'],
                  driver=version[1], cu=agents[0]['cu'], max_mhz=maximum, devices={})
    require(re.fullmatch('[0-9a-f]{64}', result['node_sha256']), 'node')
    previous = None
    for logical, identity in enumerate(identities):
        address = identity['bus']
        physical = indices[address]
        card = cards[physical]
        require(identity['runtime'] // 100000 == 701 and identity['driver'] > 0, 'HIP version')
        require(('9070 XT' if rdna else 'MI300X') in identity['product'] and
                all(agent['product'] and agent['product'].strip() == identity['product'] for agent in agents), 'product')
        require(card['sku'] and re.fullmatch(r'[A-Za-z0-9-]+', card['sku']) and
                card['sku'].upper() not in ('UNKNOWN', 'NA', 'N-A', 'NOT', 'NONE') and
                all((card[name] or 0) > 0 for name in ('power_cap_w', 'sclk_mhz', 'mclk_mhz')), 'SKU, cap or clocks')
        require(rdna or (card['compute_mode'] == 'SPX' and card['memory_mode'] in ('NPS1', 'NPS2', 'NPS4', 'NPS8')),
                'compute or memory partition')
        fixed = {key: card[key] for key in ('sku', 'power_cap_w', 'compute_mode', 'memory_mode')}
        fixed.update({key: identity[key] for key in ('product', 'runtime', 'driver')})
        require(not logical or fixed == previous, 'mixed hardware')
        previous = fixed.copy()
        fixed.update(smi=physical, bus_sha256=hashlib.sha256(address.encode()).hexdigest())
        result['devices'][str(logical)] = fixed
    return result


def admit(record):
    identities = []
    for index in range(len(record['agents'])):
        raw = probe(f'hip{index}', sys.executable, '-B', __file__, '--hip',
                    env=dict(os.environ, HIP_VISIBLE_DEVICES=str(index)))
        if not raw:
            raise ValueError('unverified HIP device')
        identities.append(json.loads(raw))
    record['binding'] = binding(record, Path('bus').read_text(), Path('driver').read_text(), identities)
    record['binding']['hip_sha256'] = digest(Path(os.environ['ROCM_PATH']) / 'lib/libamdhip64.so')


def binding_matches(plan, actual, command):
    expected = plan['binding']
    if 'selector' not in expected:
        return expected == actual
    return (expected['selector'] == 'D25c' and plan['kind'] == 'gate' and list(command) == ['true']
            and expected['exclude_sha256'] != actual['node_sha256'] and expected['partition'] == 'default'
            and actual['node_sha256'] not in expected.get('refused', {})
            and actual['device'] == expected['device'] == 'gfx1201' and actual['cu'] == expected['cu'] == 64
            and actual['rocm'] == expected['rocm'] == '7.1.0' and actual['hip_sha256'] == expected['hip_sha256']
            and '0' in actual['devices'] and all(
                card['runtime'] == expected['runtime'] == 70125424 and card['power_cap_w'] == expected['power_cap_w'] == 304
                and '9070 XT' in card['product'] for card in actual['devices'].values()))


def check_freeze(record, prior, raw, tag, command, base):
    plan = json.loads(raw)
    selected = plan['ordinals']
    if (hashlib.sha256(raw).hexdigest() != prior['sha256'] or not re.fullmatch('[a-f0-9]{40}', prior['commit'])
            or plan['worker_sha256'] != record['worker'] or plan['commands'].get(tag) != list(command)
            or not binding_matches(plan, record['binding'], command) or not selected or len(selected) != len(set(selected))
            or not set(selected) <= set(record['binding']['devices']) or not plan['files']):
        raise ValueError('not the registered measurement')
    for name, expected in plan['files'].items():
        path = (base / name).resolve(strict=True)
        if not path.is_relative_to(base):
            raise ValueError('unexpected artifact path')
        if digest(path) != expected:
            raise ValueError('artifact changed: ' + name)
    return selected


def bounded(plan, command, now):
    deadline = plan['d25']['rule']['deadline'] if 'd25' in plan else plan.get('deadline')
    if deadline is None:
        return command
    remaining = (datetime.datetime.fromisoformat(deadline) - now).total_seconds()
    if remaining <= 4:
        raise ValueError('expired registration')
    return ['timeout', '-k', '3s', f'{int(remaining - 3)}s', *command]


def execute(record, tag, command):
    if record['cpu_only']:
        if (os.getenv('PT_CPU_ONLY') != '1' or os.getenv('HIP_VISIBLE_DEVICES') != '-1'
                or os.getenv('ROCR_VISIBLE_DEVICES') != ''):
            raise ValueError('unmasked CPU command')
        return subprocess.run(command).returncode
    if not Path('freeze.json').is_file():
        raise ValueError('GPU command requires a freeze')
    prior = json.loads(Path('prior.json').read_bytes())
    raw = Path('freeze.json').read_bytes()
    plan = json.loads(raw)
    selected = check_freeze(record, prior, raw, tag, command, Path.cwd().parents[1])
    bounded(plan, command, datetime.datetime.now(datetime.timezone.utc))
    event = dict(**prior, job=record['id'], gpu=','.join(selected), meta=record['cards'],
                 binding=record['binding'], tag=tag, started=utc(), transport='slurm')

    def log(kind, **fields):
        subprocess.run([sys.executable, '-B', 'orchestration/bin/ptq', 'ledger-add',
                        json.dumps(dict(event, kind=kind, **fields))], check=True)

    kind = plan.get('kind', 'timed')
    if kind not in ('timed', 'gate', 'counter'):
        raise ValueError('unknown run type')
    log(kind + '-start')
    if kind == 'timed':
        os.environ['PT_PERFWAVE_FROZEN'] = prior['sha256']
    status = None
    try:
        status = subprocess.run(bounded(plan, command, datetime.datetime.now(datetime.timezone.utc))).returncode
        return status
    finally:
        log(kind + '-exit', returncode=status)


def inventory(device):
    use = probe('use', 'rocm-smi', '--showuse')
    pids = probe('pids', 'rocm-smi', '--showpidgpus')
    version = Path(os.environ['ROCM_PATH']) / '.info/version'
    record = dict(id=os.environ['SLURM_JOB_ID'], device=device, idle=idle(use, pids, os.environ['SLURM_JOB_GPUS']),
                  gpus=os.environ.get('SLURM_JOB_GPUS'), rocm=version.read_text().strip() if version.exists() else None)
    probe('tools', 'bash', '-c', '''for tool in hipcc cmake ninja g++ python3 pip patch ld.lld; do
        command -v "$tool" && "$tool" --version | head -2; done
        ls -d /opt/rocm*; cat /etc/os-release; free -g; df -h . /tmp''')
    if record['idle']:
        agents, cards = devices(probe('info', 'rocminfo'),
                                probe('cards', 'rocm-smi', '--showproductname', '--showmaxpower', '-c'),
                                probe('mode', 'rocm-smi', '--showcomputepartition', '--showmemorypartition'))
        record.update(agents=agents, cards=cards)
        probe('bus', 'rocm-smi', '--showbus')
        probe('driver', 'rocm-smi', '--showdriverversion')
        expected = 'gfx1201' if device == 'gfx1201' else 'gfx942'
        record['matches'] = bool(agents and all(agent['arch'] == expected and agent['cu'] and
                                 (device == 'gfx1201' or device.upper() in (agent['product'] or '').upper())
                                 for agent in agents))
    return record


def main(device, tag, *command):
    if (not os.environ.get('SLURM_JOB_ID', '').isdigit() or os.environ.get('SLURM_JOB_NAME') != 'pt-' + tag
            or os.environ.get('SLURM_JOB_NUM_NODES') != '1' or not os.environ.get('SLURM_JOB_GPUS')):
        sys.exit('expected a single-node pt-* GPU allocation')
    record = dict(start=utc(), worker=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  node_sha256=hashlib.sha256(os.environ['SLURMD_NODENAME'].encode()).hexdigest(),
                  id=os.environ['SLURM_JOB_ID'], device=device, cpu_only=os.environ['PT_CPU_ONLY'] == '1')
    try:
        if record['cpu_only']:
            if not command or os.getenv('HIP_VISIBLE_DEVICES') != '-1' or os.getenv('ROCR_VISIBLE_DEVICES') != '':
                sys.exit('CPU-only job needs a masked command')
        else:
            if command and not Path('freeze.json').is_file():
                sys.exit('GPU command requires a freeze')
            record.update(inventory(device))
            if not record.get('matches'):
                sys.exit('busy, missing telemetry or wrong device')
        if not command:
            counters = probe('available', 'rocprofv3', '--list-avail')
            names = sorted(set(re.findall(r'^Counter_Name\s*:\s*(\S+)', counters, re.M)))
            record.update(counters=len(names), inventory_sha256=hashlib.sha256(Path('available').read_bytes()).hexdigest())
            Path('counters').write_text(''.join(name + '\n' for name in names))
            if device == 'mi300x' and record['rocm'] == '7.1.0':
                admit(record)
            return 0 if names else 3
        os.environ['PT_JOB_DIR'] = os.getcwd()
        record['command_sha256'] = hashlib.sha256(json.dumps(command).encode()).hexdigest()
        if not record['cpu_only']:
            admit(record)
        Path('preflight.json').write_text(json.dumps(record, sort_keys=True, indent=2) + '\n')
        record['returncode'] = execute(record, tag, command)
        if not record['cpu_only']:
            probe('use-after', 'rocm-smi', '--showuse')
            probe('clocks-after', 'rocm-smi', '-c')
        return record['returncode']
    finally:
        record['end'] = utc()
        Path('receipt.json').write_text(json.dumps(record, sort_keys=True, indent=2) + '\n')


if __name__ == '__main__':
    if sys.argv[1:] == ['--hip']:
        sys.exit(hip_identity())
    sys.exit(main(*sys.argv[1:]))
