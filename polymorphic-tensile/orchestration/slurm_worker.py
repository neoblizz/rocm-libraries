"""Usage: staged by bin/ptslurm as worker.py DEVICE TAG [CMD ...] on a compute node."""

import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


RADEON = 'AMD Radeon RX 9070 XT'
GENERIC = 'AMD Radeon Graphics'
P5 = dict(vendor='0x1002', device='0x75a3', revision='0x00', vram_gib=288, global_pool_kib=301973504,
          power_cap_w=1400, cu=256, arch='gfx950', compute_mode='SPX', memory_mode='NPS1')
P5_RUNTIME = {'7.2.0': 70226015, '7.2.2': 70253211}
D25D = dict(source='libdrm-2.4.128/data/amdgpu.ids:591',
            ids_sha256='392124cc7a41fefc6493c598b8b18b2b0e48874f7311a3341e560e02d696ceb0',
            vendor='0x1002', device='0x7550', revision='0xc0', product=RADEON, fallback=GENERIC,
            vram_gib=16, global_pool_kib=16695296, power_cap_w=304, cu=64, arch='gfx1201')
D21B = dict(source='libdrm-2.4.128/data/amdgpu.ids:584', ids_sha256=D25D['ids_sha256'],
            vendor='0x1002', device='0x74a1', revision='0x00', product='AMD Instinct MI300X', fallback=GENERIC,
            vram_gib=192, global_pool_kib=201310208, power_cap_w=750, cu=304, arch='gfx942',
            sku='M3000100', compute_mode='SPX', memory_mode='NPS1',
            node_sha256='fa72264aabfce012d4d1e348dd1645699fcd0b1844c81223ff82b478f585122a',
            smi0_bus_sha256='ca68a4e272b07a22620b9d88131b6136190abb9929841d29aface8379af587d8')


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


def devices(info, smi, partitions, pci_only=False):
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
            if pci_only or arch == 'gfx942' or (result[-1]['product'] or '').strip() == GENERIC:
                heap = field(agent, r'Segment:\s+GLOBAL; FLAGS: COARSE GRAINED\s+Size:\s+(\d+)\(0x[0-9a-f]+\) KB', int)
                if heap is not None:
                    result[-1]['global_pool_kib'] = heap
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


def pci_fields(address, root=Path('/sys/bus/pci/devices')):
    if not re.fullmatch(r'[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]', address):
        raise ValueError('invalid PCI bus')
    folder = root / address
    fields = {name: (folder / name).read_text().strip().lower() for name in ('vendor', 'device', 'revision')}
    fields['vram_bytes'] = int((folder / 'mem_info_vram_total').read_text().strip())
    return fields


def witnessed(fields, rule=D25D):
    total = fields.get('vram_bytes')
    return (all(fields.get(key) == rule[key] for key in ('vendor', 'device', 'revision', 'global_pool_kib'))
            and isinstance(total, int) and total % (2**20) == 0
            and rule['global_pool_kib'] * 1024 <= total <= rule['vram_gib'] * 2**30)


def d21b(record):
    return record['device'] == 'mi300x' and (record.get('d21c') or record['node_sha256'] == D21B['node_sha256'])


def excluded(physical, card, bus_hash, historical):
    """D21b: B30's incomplete physical device stays out, including if its clock reappears."""
    if historical and physical == '0':
        if bus_hash != D21B['smi0_bus_sha256']:
            raise ValueError('admission: changed B30 SMI 0 bus')
        return ['B30 missing mclk_mhz']
    missing = [key for key in ('sclk_mhz', 'mclk_mhz', 'power_cap_w') if not (card.get(key) or 0) > 0]
    missing.extend(key for key in ('sku', 'compute_mode', 'memory_mode') if not card.get(key))
    return missing


def binding(record, bus, driver, identities):
    def require(condition, why):
        if not condition:
            raise ValueError('admission: ' + why)

    pci_only = record.get('pci_only', False)
    rdna = record['device'] == 'gfx1201'
    transfer = pci_only and record['device'] == 'mi355x'
    require(rdna or transfer or record['device'] == 'mi300x', 'inventory only')
    rule = P5 if transfer else D25D if rdna else D21B
    require(record['idle'] and record['matches'] and (record['rocm'] in P5_RUNTIME if transfer else record['rocm'] == '7.1.0'),
            'idle, device or ROCm')
    cards, agents = record['cards'], record['agents']
    assigned = record['gpus'].split(',')
    require((len(assigned) == 1 if transfer else assigned == list(map(str, range(len(assigned)))))
            and len(agents) == len(assigned) == len(identities)
            and set(cards) == set(assigned), 'incomplete or noncontiguous allocation')
    buses = re.findall(r'GPU\[(\d+)\]\s*:\s*PCI Bus:\s*([\da-f]{4}:[\da-f]{2}:[\da-f]{2}\.\d)\s*$', bus, re.I | re.M)
    indices = {address.lower(): gpu for gpu, address in buses}
    require(len(buses) == len(indices) == len(assigned) and set(indices.values()) == set(assigned)
            and set(indices) == {identity['bus'] for identity in identities}, 'PCI mapping')
    version = re.search(r'^Driver version:\s*(\S+)', driver, re.M)
    require(version and re.fullmatch('[0-9][0-9a-zA-Z.+_-]+', version[1]), 'driver report')
    maximum = agents[0]['max_mhz']
    require(maximum and maximum > 0 and all(agent['max_mhz'] == maximum and agent['cu'] == rule['cu']
            and agent['arch'] == rule['arch'] for agent in agents), 'arch, CU count or clock')
    result = dict(node_sha256=record['node_sha256'], device=record['device'], rocm=record['rocm'],
                  driver=version[1], cu=agents[0]['cu'], max_mhz=maximum, devices={})
    require(re.fullmatch('[0-9a-f]{64}', result['node_sha256']), 'node')
    cdna = d21b(record)
    require(not pci_only or rdna or transfer or cdna, 'D21b mandatory')
    historical = record['node_sha256'] == D21B['node_sha256']
    if cdna:
        require(1 <= len(assigned) <= 8 and (not historical or len(assigned) == 8), 'partial B30 allocation')
        witness_rule = dict(D21B, node_sha256=record['node_sha256'], smi0_bus_sha256=D21B['smi0_bus_sha256']
                            if historical else None)
        if pci_only:
            for key in ('product', 'fallback'):
                del witness_rule[key]
        result.update(d21b=witness_rule, excluded={})
    previous = None
    for logical, identity in enumerate(identities):
        address = identity['bus']
        physical = indices[address]
        card = cards[physical]
        require(identity['runtime'] // 100000 == (702 if transfer else 701) and identity['driver'] > 0, 'HIP version')
        if transfer:
            require(identity['runtime'] == identity['driver'] == P5_RUNTIME[record['rocm']], 'P5 runtime pair')
        product = identity.get('product')
        if not pci_only:
            require(all(agent['product'] and agent['product'].strip() == product for agent in agents), 'product disagreement')
        bus_hash = hashlib.sha256(address.encode()).hexdigest()
        if cdna:
            missing = excluded(physical, card, bus_hash, historical)
            if missing:
                result['excluded'][str(logical)] = dict(smi=physical, bus_sha256=bus_hash, reason=missing)
                continue
            require(all(card[key] == D21B[key] for key in ('sku', 'compute_mode', 'memory_mode', 'power_cap_w')),
                    'D21b SKU, mode or power cap')
            require(pci_only or product in (GENERIC, D21B['product']), 'D21b product')
        need_proof = pci_only or ((rdna or cdna) and product == GENERIC) or (cdna and record.get('d21c'))
        if need_proof:
            require(all(agent.get('global_pool_kib') == rule['global_pool_kib'] for agent in agents)
                    and card['power_cap_w'] == rule['power_cap_w'], 'VRAM pool or power cap')
            witness = dict(identity.get('pci', {}), global_pool_kib=agents[0]['global_pool_kib'])
            require(witnessed(witness, rule), 'PCI or VRAM witness')
        else:
            require(product == RADEON if rdna else 'MI300X' in product, 'product')
        require(((transfer and card['sku'] in (None, 'N/A')) or (card['sku'] and re.fullmatch(r'[A-Za-z0-9-]+', card['sku'])
                and card['sku'].upper() not in ('UNKNOWN', 'NA', 'N-A', 'NOT', 'NONE'))) and
                all((card[name] or 0) > 0 for name in ('power_cap_w', 'sclk_mhz', 'mclk_mhz')), 'SKU, cap or clocks')
        require(not transfer or all(card[key] == P5[key] for key in ('compute_mode', 'memory_mode')), 'P5 mode')
        require(rdna or (card['compute_mode'] == 'SPX' and card['memory_mode'] in ('NPS1', 'NPS2', 'NPS4', 'NPS8')),
                'compute or memory partition')
        fixed = {key: card[key] for key in ('sku', 'power_cap_w', 'compute_mode', 'memory_mode')}
        fixed.update({key: identity[key] for key in ('runtime', 'driver')})
        if pci_only:
            fixed.update(pci=witness)
        elif need_proof:
            fixed.update(product=rule['product'], reported_product=product, product_witness=witness)
        else:
            fixed.update(product=product)
        require(previous is None or fixed == previous, 'mixed hardware')
        previous = fixed.copy()
        fixed.update(smi=physical, bus_sha256=bus_hash)
        result['devices'][str(logical)] = fixed
    require(result['devices'], 'no complete device')
    return result


def admit(record):
    identities = []
    for index in range(len(record['agents'])):
        raw = probe(f'hip{index}', sys.executable, '-B', __file__, '--hip',
                    env=dict(os.environ, HIP_VISIBLE_DEVICES=str(index)))
        if not raw:
            raise ValueError('unverified HIP device')
        identity = json.loads(raw)
        if record.get('pci_only') or d21b(record) or (record['device'] == 'gfx1201' and identity['product'] == GENERIC):
            identity['pci'] = pci_fields(identity['bus'])
            Path(f'pci{index}.json').write_text(json.dumps(identity['pci'], sort_keys=True) + '\n')
        identities.append(identity)
    record['binding'] = binding(record, Path('bus').read_text(), Path('driver').read_text(), identities)
    record['binding']['hip_sha256'] = digest(Path(os.environ['ROCM_PATH']) / 'lib/libamdhip64.so')


def binding_matches(plan, actual, command):
    expected = plan['binding']
    if 'selector' not in expected:
        return expected == actual
    amended = expected['selector'] == 'D25d'
    if amended and (expected.get('witness') != D25D or expected.get('refused')):
        return False
    for card in actual['devices'].values():
        if 'reported_product' in card or 'product_witness' in card:
            if not amended or card.get('reported_product') != GENERIC or not witnessed(card.get('product_witness', {})):
                return False
    return (expected['selector'] in ('D25c', 'D25d') and plan['kind'] == 'gate' and list(command) == ['true']
            and expected['exclude_sha256'] != actual['node_sha256'] and expected['partition'] == 'default'
            and actual['node_sha256'] not in expected.get('refused', {})
            and actual['device'] == expected['device'] == 'gfx1201' and actual['cu'] == expected['cu'] == 64
            and actual['rocm'] == expected['rocm'] == '7.1.0' and actual['hip_sha256'] == expected['hip_sha256']
            and '0' in actual['devices'] and all(
                card['runtime'] == expected['runtime'] == 70125424 and card['power_cap_w'] == expected['power_cap_w'] == 304
                and card['product'] == RADEON for card in actual['devices'].values()))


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
    pci_only = os.getenv('PT_SLURM_CAMPAIGN') in ('codex-burst12', 'codex-rdna13')
    assigned = os.environ['SLURM_JOB_GPUS']
    if device == 'mi355x':
        visible = re.findall(r'GPU\[(\d+)\]\s*:\s*GPU use \(%\):', use)
        if not pci_only or not assigned.isdigit() or len(visible) != 1:
            raise ValueError('one reserved and one visible GPU required')
        assigned = visible[0]
    record = dict(id=os.environ['SLURM_JOB_ID'], device=device, idle=idle(use, pids, assigned),
                  gpus=assigned, rocm=version.read_text().strip() if version.exists() else None)
    if pci_only:
        record['pci_only'] = True
    probe('tools', 'bash', '-c', '''for tool in hipcc cmake ninja g++ python3 pip patch ld.lld; do
        command -v "$tool" && "$tool" --version | head -2; done
        ls -d /opt/rocm*; cat /etc/os-release; free -g; df -h . /tmp''')
    if record['idle']:
        agents, cards = devices(probe('info', 'rocminfo'),
                                probe('cards', 'rocm-smi', '--showproductname', '--showmaxpower', '-c'),
                                probe('mode', 'rocm-smi', '--showcomputepartition', '--showmemorypartition'), pci_only)
        record.update(agents=agents, cards=cards)
        probe('bus', 'rocm-smi', '--showbus')
        probe('driver', 'rocm-smi', '--showdriverversion')
        expected = 'gfx1201' if device == 'gfx1201' else 'gfx950' if device == 'mi355x' else 'gfx942'
        record['matches'] = bool(agents and all(agent['arch'] == expected and agent['cu'] and
                                 (pci_only or device == 'gfx1201' or device.upper() in (agent['product'] or '').upper()
                                  or (device == 'mi300x' and (agent['product'] or '').strip() == GENERIC))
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
            if device == 'mi300x':
                record['d21c'] = True
            if not record.get('matches'):
                sys.exit('busy, missing telemetry or wrong device')
        if not command:
            if record.get('pci_only'):
                admit(record)
            counters = probe('available', 'rocprofv3', '--list-avail')
            names = sorted(set(re.findall(r'^Counter_Name\s*:\s*(\S+)', counters, re.M)))
            record.update(counters=len(names), inventory_sha256=hashlib.sha256(Path('available').read_bytes()).hexdigest())
            Path('counters').write_text(''.join(name + '\n' for name in names))
            if not record.get('pci_only') and device == 'mi300x' and record['rocm'] == '7.1.0':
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
