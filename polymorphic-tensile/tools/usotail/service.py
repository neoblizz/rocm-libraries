"""Usage: bare MI300X service imported by usotail.bare and the two-layout worker."""

import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import time

from guard import check, encode, sha, utc, write
from kstart.worker import bracket
from usotail import worker


RUNTIME = '36fb0b132fafa496996d2c5a433ed80f8fb3b10e8ea7966e67241d2ef89dc39d'
GPU = '1'
DEVICE = dict(physical=GPU, lane='bare', ordinal=0, count=1, match='SMI bus == HIP bus', runtime=RUNTIME)
SINGLE = 'SINGLE 1 BUS_MATCH 1\n'


def resource(stack):
    check(not os.environ.get('SLURM_JOB_ID'), 'bare node only')
    with (Path.home() / 'pt-locks/gpu-local.lock').open('a') as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            pass
        else:
            raise ValueError('not under gpu-lock')
    for path in (Path.home() / '.pt-gfx942-service.lock', worker.ROOT.parent / ('gpu' + GPU + '.lock')):
        handle = stack.enter_context(path.open('a'))
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)


def visible_gpu(bus):
    check(re.fullmatch(r'[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]', bus), 'invalid PCI domain')
    render, = (Path('/sys/bus/pci/devices') / bus / 'drm').glob('renderD*')
    minor = render.name.removeprefix('renderD')
    ids = []
    for node in Path('/sys/class/kfd/kfd/topology/nodes').iterdir():
        try:
            properties = (node / 'properties').read_text().splitlines()
        except PermissionError:
            continue
        if ['drm_render_minor', minor] in [line.split() for line in properties]:
            ids.append((node / 'gpu_id').read_text().strip())
    check(len(ids) == 1 and re.fullmatch('[1-9][0-9]*', ids[0]), 'no unique visible GPU mapping')
    return ids[0]


def available():
    result = subprocess.check_output(['/opt/rocm/bin/rocm-smi', '--showuse', '--showmemuse', '--showclocks',
                                      '--showproductname', '--showbus', '--json'], stderr=subprocess.PIPE, timeout=20)
    cards = json.loads(result)
    check(set(cards) == {'card' + str(num) for num in range(8)}, 'expected bare eight-device node')
    card = cards['card' + GPU]
    check(card['Card Model'] in ('0x74a1', '0x74a9'), 'wrong MI300X')
    gpu = visible_gpu(card['PCI Bus'].lower())
    proc = Path('/sys/class/kfd/kfd/proc')
    check(proc.is_dir(), 'KFD unavailable')
    if (int(card['GPU use (%)']) or int(card['GPU Memory Allocated (VRAM%)'])
            or any(path.read_text().strip() == gpu for path in proc.glob('*/queues/*/gpuid'))
            or any(int(path.read_text()) for path in proc.glob('*/vram_' + gpu))):
        raise BlockingIOError('allocated GPU busy')
    clocks = {name: card[name + ' clock speed:'].strip('()') for name in ('sclk', 'mclk')}
    check(all(re.fullmatch('[1-9][0-9]*Mhz', value) for value in clocks.values()), 'invalid clock')
    return card['PCI Bus'], dict(check='smi+kfd', model=card['Card Model'], **clocks)


def attempt(directory, pins, env, profile=None):
    directory.mkdir()
    check(pins['allocation'] == DEVICE and pins['runtime'] == RUNTIME, 'device binding')
    begin = dict(pins=pins, opening=bracket(), started=utc())
    write(directory / 'begin.json', begin)
    before = after = launched = status = pmc = None
    output = errors = b''
    outcome = 'interrupted'
    try:
        bus, _ = available()
        time.sleep(1)
        confirmed, before = available()
        check(confirmed == bus, 'device changed')
        launched = utc()
        result = subprocess.run(list(map(str, pins['argv'])), env=dict(env, ROCR_VISIBLE_DEVICES=GPU, PT_USOTAIL_BUS=bus,
                                PT_USOTAIL_LOCKED='1'), capture_output=True, timeout=120)
        output, errors, status = result.stdout, result.stderr, result.returncode
        time.sleep(1)
        confirmed, after = available()
        check(confirmed == bus, 'device changed')
        if profile and not status:
            pmc = profile(directory)
        outcome = 'complete' if status == 0 else 'rejected'
    except BlockingIOError:
        outcome = 'interference' if launched else 'busy'
    except subprocess.TimeoutExpired as exc:
        output, errors = exc.stdout or b'', exc.stderr or b''
    finally:
        for name, raw in [('stdout', output), ('stderr', errors)]:
            with (directory / name).open('xb') as stream:
                stream.write(raw)
        end = dict(ended=utc(), launched=launched, status=status, outcome=outcome, before=before, after=after,
                   stdout_sha256=sha(output), stderr_sha256=sha(errors), begin_sha256=sha(encode(begin)),
                   pmc_sha256=sha(encode(pmc)) if pmc else None)
        write(directory / 'end.json', end)
    closing = bracket()
    write(directory / 'closing.json', closing)
    return dict(begin=begin, end=end, closing=closing, stdout=output.decode('ascii'), pmc=pmc)
