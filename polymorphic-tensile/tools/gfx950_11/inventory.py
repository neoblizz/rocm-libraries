#!/usr/bin/env python3
"""Usage: python3 -B inventory.py (Slurm compute only; stage with the Q1 worker as slurm_worker.py)."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def match(pattern, text):
    found = re.search(pattern, text, re.M | re.I)
    return found[1].strip() if found else None


def observe(worker):
    probe = worker.probe
    rocm = Path(os.environ['ROCM_PATH'])
    use = probe('use', 'rocm-smi', '--showuse')
    pids = probe('pids', 'rocm-smi', '--showpidgpus')
    detail = probe('detail', 'rocm-smi', '--showpids', 'details')
    cards = probe('cards', 'rocm-smi', '--showproductname', '--showmaxpower', '-c')
    mode = probe('mode', 'rocm-smi', '--showcomputepartition', '--showmemorypartition')
    bus = probe('bus', 'rocm-smi', '--showbus')
    driver = probe('driver', 'rocm-smi', '--showdriverversion')
    probe('pci', 'rocm-smi', '--showid', '--showmemuse', '--json')
    version = rocm / '.info/version'
    lib = rocm / 'lib/libamdhip64.so'
    record = dict(node_sha256=sha(os.environ['SLURMD_NODENAME']),
                  rocm=version.read_text().strip() if version.exists() else None,
                  hip_sha256=worker.digest(lib) if lib.is_file() else None,
                  driver=match(r'^Driver version:\s*(\S+)', driver),
                  rocprofv3=bool(shutil.which('rocprofv3')),
                  inventory_sha256=worker.digest(Path(__file__)),
                  worker_sha256=worker.digest(Path(worker.__file__)))
    visible = re.findall(r'GPU\[(\d+)\]\s*:\s*GPU use \(%\):', use)
    record['idle'] = len(visible) == 1 and worker.idle(use, pids, visible[0])
    record['process_detail_available'] = bool(detail)
    info = probe('info', 'rocminfo') if len(visible) == 1 else ''
    agents, stats = worker.devices(info, cards, mode)
    record.update(agents=agents, cards=stats)
    if len(agents) == 1:
        agent = next((text for text in re.split(r'^\s*Agent\s+\d+\s*$', info, flags=re.M)
                      if re.search(r'^\s*Name:\s*gfx950\s*$', text, re.M)), '')
        record['agent_chip'] = match(r'^\s*Chip ID:\s*(\d+)', agent)
    if not record['idle'] or len(agents) != 1 or agents[0]['arch'] != 'gfx950':
        return record
    raw = probe('hip', sys.executable, '-B', worker.__file__, '--hip')
    if not raw:
        return record
    hip = json.loads(raw)
    address = hip.pop('bus').lower()
    addresses = re.findall(r'GPU\[(\d+)\]\s*:\s*PCI Bus:\s*([\da-f]{4}:[\da-f]{2}:[\da-f]{2}\.\d)', bus, re.I)
    same = [(index, pci.lower()) for index, pci in addresses] == [(visible[0], address)]
    record.update(hip=hip, bus_sha256=sha(address), pci_match=same)
    if same:
        device = Path('/sys/bus/pci/devices') / address / 'device'
        record['pci_id'] = device.read_text().strip().lower() if device.exists() else None
    return record


def main():
    if not (os.getenv('SLURM_JOB_ID', '').isdigit() and os.getenv('SLURM_JOB_NUM_NODES') == '1'
            and os.getenv('SLURM_JOB_GPUS', '').isdigit() and os.getenv('PT_CPU_ONLY') == '0'
            and os.getenv('SLURM_JOB_NAME', '').startswith('pt-p5-')):
        sys.exit('one Slurm GPU required')
    import slurm_worker as worker

    if worker.digest(Path(worker.__file__)) != 'af6c9ec8d8e0316e7c583dbcfbe3c9594ad045a1793bb683739b85126d7188f9':
        sys.exit('Q1 worker changed')
    record = dict(start=worker.utc())
    try:
        record.update(observe(worker))
        worker.probe('tools', 'bash', '-c', '''for tool in hipcc amdclang++ cmake ninja g++ python3 pip patch ld.lld; do
            command -v "$tool" && "$tool" --version | head -2; done
            ls -d /opt/rocm*; cat /etc/os-release; free -g; df -h . /tmp
            python3 -m pip list --disable-pip-version-check | grep -Ei 'cmake|ninja|pyyaml|nanobind|setuptools|msgpack|invoke' ''')
        if record['rocprofv3'] and record['idle']:
            worker.probe('profiler-version', 'rocprofv3', '--version')
    finally:
        record['end'] = worker.utc()
        Path('receipt.json').write_text(json.dumps(record, sort_keys=True, indent=2) + '\n')
    return 0 if record.get('pci_id') and record.get('pci_match') else 3


if __name__ == '__main__':
    sys.exit(main())
