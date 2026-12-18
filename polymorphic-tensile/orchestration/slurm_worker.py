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


def probe(name, *command):
    try:
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=45)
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
            record.update(inventory(device))
            if not record.get('matches'):
                sys.exit('busy, missing telemetry or wrong device')
        if not command:
            counters = probe('available', 'rocprofv3', '--list-avail')
            names = sorted(set(re.findall(r'^Counter_Name\s*:\s*(\S+)', counters, re.M)))
            record.update(counters=len(names), inventory_sha256=hashlib.sha256(Path('available').read_bytes()).hexdigest())
            Path('counters').write_text(''.join(name + '\n' for name in names))
            return 0 if names else 3
        os.environ['PT_JOB_DIR'] = os.getcwd()
        record['command_sha256'] = hashlib.sha256(json.dumps(command).encode()).hexdigest()
        record['returncode'] = subprocess.run(command).returncode
        return record['returncode']
    finally:
        record['end'] = utc()
        Path('receipt.json').write_text(json.dumps(record, sort_keys=True, indent=2) + '\n')


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:]))
