"""Usage: shared contract for splitx.prepare, splitx.collect and splitx.audit."""

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import re

from graph_origami.evidence import ROOT, encode, parse, require, sha


PANEL = '5ecb01fd1f70909cb81dbd74ced6631c74df19a6'
PLAN = 'b730e78f39c8106989d5b6ef851de0c91112c3e27fb806167236802d41bc5af2'
OUT = ROOT / 'graph/splitx'
DATA = Path.home() / 'pt-data/codex-splitx'
ARCH = {'local': 'gfx1201', 'bare': 'gfx942', 'scheduled': 'gfx942'}
SOURCE = ('tools/splitx/probe.cpp', 'tools/splitx/protocol.py', 'tools/splitx/collect.py',
          'tools/graph_origami/evidence.py', 'orchestration/gpu-lock.sh', 'bench/gfx1201/gpu_busy_check.sh')
ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'


def utc():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def timestamp(value):
    require(isinstance(value, str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}\+00:00', value,
                                                   re.ASCII), 'UTC timestamp')
    return datetime.fromisoformat(value).timestamp()


def canonical(raw):
    value = parse(raw)
    require(encode(value) == raw, 'noncanonical bytes or types')
    return value


def read(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1, 'irregular file ' + path.name)
    return canonical(path.read_bytes())


def plan():
    raw = (OUT / 'plan.json').read_bytes()
    require(sha(raw) == PLAN, 'not the approved plan')
    return canonical(raw)


def source():
    return {name: sha((ROOT / name).read_bytes()) for name in SOURCE}


def uid_number(uid):
    require(re.fullmatch('0u[1-9A-Za-z][0-9A-Za-z]{0,10}', uid), 'base62 UID')
    number = 0
    for digit in uid[2:]:
        number = number * 62 + ALPHABET.index(digit)
    require(0 < number < 2**64, 'UID range')
    return number


def placement(frame):
    counts = Counter()
    known = {}
    for row in frame['rows']:
        if row['arch'] == 'gfx1201':
            known[row['uid']] = 'local'
        elif row['uid'] not in known:
            family = row['stratum']
            known[row['uid']] = ('bare', 'scheduled')[counts[family] % 2]
            counts[family] += 1
    return {row['id']: known[row['uid']] for row in frame['rows']}


def command(frame, row, captures=None):
    cell, arch = row['cell'], row['arch']
    panel = frame['panels'][arch]
    pin = panel['kernels'][row['uid']]
    recipe = pin['recipe']
    require(recipe['index'] == row['index'] and recipe['uid'] == row['uid'] and recipe['arch'] == arch
            and recipe['symbol_sha256'] == row['symbol'], 'not the compiled recipe')
    size = recipe['size']
    group = size['workGroupMappingXCCGroup']
    if group == -1:
        group = 32 if arch == 'gfx1201' else 304
    word = (group << 22) | (size['workGroupMappingXCC'] << 16) | size['workGroupMapping']
    post = panel['post'].replace('PostGSU2_', f"PostGSU{row['parts']}_")
    if captures is not None:
        require(len(captures) == 3 and all(re.fullmatch('[a-f0-9]{64}', value) for value in captures),
                'missing normalized packets')
    return list(map(str, ['measure' if captures else 'gate', arch, cell['M'], cell['N'], cell['K'],
                          row['index'], uid_number(row['uid']), row['symbol'], post, row['parts'], row['tiles'],
                          pin['threads'], pin['abi']['packed'], word, *(captures or ['-', '-', '-'])]))


def envelope(stage, build, pin, freeze=None, capture=None):
    require(stage in ('gate', 'measure') and (stage == 'gate') == (freeze is None and capture is None)
            and (stage == 'gate' or (freeze and capture)), 'stage evidence')
    require(re.fullmatch('[a-f0-9]{40}', pin), 'published stage pin')
    return dict(stage=stage, panel=PANEL, plan_sha256=PLAN, code_pin=pin, build_sha256=sha(encode(build)),
                approved={'panel': PANEL} if stage == 'gate' else {'panel': PANEL, 'freeze': pin},
                freeze_sha256=sha(encode(freeze)) if freeze else None,
                gate_sha256=sha(encode(capture)) if capture else None)


def binding(permit, build, lane, row, args):
    arch = ARCH[lane]
    require(row['arch'] == arch, 'wrong device lane')
    return dict(permit=permit, lane=lane, id=row['id'], args=args, sources=build['sources'],
                image_sha256=build['executables'][arch], library_manifest_sha256=build['artifacts'][arch])
