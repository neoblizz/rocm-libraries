"""Usage: tools/sign12/join.sh build | freeze | stage | run | fetch. No GEMM or case data."""

import argparse
from datetime import datetime
from itertools import product
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from busyrate9 import acquire
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified


DATA = Path.home() / 'pt-data/codex-sign12'
OUT = ROOT / 'graph/codex-sign12'
PLAN = OUT / 'join.json'
PROOF = ROOT / 'graph/edits/codex-sign12-join.json'
TOOLS = ('tools/sign12/join.cpp', 'tools/sign12/join.sh', 'tools/sign12/join.py', 'tools/sign12/rates.py',
         'tools/sign12/clear.py', 'tools/model12/pool.sh')
DEVICES = ('0', '1')
SPLITS = (2, 4, 8)
BYTES = (2, 4)
WORDS = (1, 2, 4, 8, 16)
VISITS, HOT = 15, 8
TAG = 'join1'


def grids(parts):
    require(parts in SPLITS, 'unmeasured fan-in')
    return tuple(tiles for tiles in (1, 8, 38, 76, 152) if parts * tiles <= 304)


def commands():
    return [dict(id=f'join-{parts}-{width}-{tiles}', argv=[str(parts), str(width), str(tiles)])
            for parts, width in product(SPLITS, BYTES) for tiles in grids(parts)]


def isa(code, metadata):
    blocks = re.split(r'(?m)^[0-9a-f]+ <([^>]+)>:\s*$', code)
    programs = unique(zip(blocks[1::2], blocks[2::2], strict=True))
    widths = {2: 'short', 4: 'dword', 8: 'dwordx2', 16: 'dwordx4'}
    result = []
    for parts, lanes, width in product(SPLITS, (1, 2, 4), BYTES):
        name = f'_Z8exchangeILj{parts}ELj{lanes}ELj{width}EEv7Buffersjjjj'
        entry, = [section for section in metadata.split('  - .agpr_count:')
                  if re.search(rf'(?m)^\s*\.name:\s+{name}\s*$', section)]
        fields = dict(re.findall(r'(?m)^\s*\.(\w+):\s+(\d+)\s*$', entry))
        require(fields['wavefront_size'] == '64' and all(fields[key] == '0' for key in
                ('vgpr_spill_count', 'sgpr_spill_count', 'private_segment_fixed_size')), 'wrong wave or spill')
        lines = [line.split('//', 1)[0].strip() for line in programs[name].splitlines() if line.strip()]
        ops = [line.split()[0] for line in lines]
        require(not any(op.startswith(('scratch_', 's_memtime', 's_memrealtime', 'buffer_inv', 'buffer_wbl2'))
                        for op in ops), 'synthetic scratch, timestamp or HIP fence')
        atomic, = [index for index, line in enumerate(lines) if line.startswith('s_atomic_dec ') and 'glc' in line]
        require(ops.count('s_atomic_dec') == 1 and 'vmcnt(0)' in lines[atomic - 1]
                and 'lgkmcnt(0)' in lines[atomic + 1], 'unfenced scalar publication')
        flag = [index for index, line in enumerate(lines) if re.match('s_(load|store)_dword .* glc', line)]
        require([ops[index] for index in flag] == (['s_load_dword', 's_store_dword'] if parts == 2 else [])
                and (not flag or 'lgkmcnt(0)' in lines[flag[0] + 1]), 'wrong poll/reset')
        workspace = [line.split()[0] for line in lines if 'sc0 sc1' in line]
        packet = widths[4 * lanes]
        reads = 1 if parts == 2 else parts
        require(workspace == ['global_store_' + packet] + ['global_load_' + packet] * reads
                and sorted(line.split()[0] for line in lines if line.startswith('global_store_') and 'sc0 sc1' not in line)
                == sorted(['global_store_byte', 'global_store_' + widths[width * lanes]]), 'wrong memory traffic')
        result.append(dict(parts=parts, vector=lanes, output_bytes=width, vgprs=int(fields['vgpr_count']),
                           sgprs=int(fields['sgpr_count']), spills=0, polls=len(flag) // 2, decrement=1,
                           read_packets=reads, winner_bytes=1, workspace_packet=packet))
    return result


def design(folder):
    files = unique((name, digest) for digest, name in (line.split() for line in
                   (folder / 'manifest').read_text().splitlines()))
    require(set(files) == {'probe.cpp', 'probe', 'kernel.hsaco', 'code.s', 'meta.txt', acquire.HIP}
            and files[acquire.HIP] == '36fb0b132fafa496996d2c5a433ed80f8fb3b10e8ea7966e67241d2ef89dc39d'
            and all(re.fullmatch('[a-f0-9]{64}', value) for value in files.values()), 'wrong pool build')
    require(all(files[name] == acquire.digest(folder / name) for name in ('probe.cpp', 'code.s', 'meta.txt'))
            and files['probe.cpp'] == acquire.digest(ROOT / TOOLS[0]), 'build drift')
    programs = isa((folder / 'code.s').read_text(), (folder / 'meta.txt').read_text())
    settings = dict(program='probe', arch='gfx942', sku='M3000100', cus=304, power_cap_w=750, threads=256,
                    wavefront=64, isa=programs, warm=HOT, hot=HOT, visits=VISITS, order=['WJJW', 'JWWJ'],
                    cells=len(commands()) * len(WORDS), words=list(WORDS), slot='one per wave and output tile',
                    words_proxy='u=MT0*MT1/256 including edge padding. Real edge payload may be smaller.',
                    W='g full partial planes f32', J='fixed2 one plane plus retained local; elect4/8 all planes',
                    estimator='Median over 30 visits of (two sums of 8 J minus two sums of 8 W)/16 in us',
                    guard='All slots positive finite times; exact workspace, output, per-wave winners, reset, progress, '
                          'metadata. Per lane all 120 medians >0; median H4-3H2 (40), H8-7H2 (30) each <0.',
                    timeout=240, reference_cycles_us=2100)
    return dict(schema='sign12/join/1', mode='join', files=files, design=settings,
                staged={name: acquire.digest(ROOT / name) for name in (*acquire.STAGED, *TOOLS)},
                shards={gpu: commands() for gpu in DEVICES}, structural_changes=[], deployment=False,
                nodes=['GlobalSplitU', 'LocalSplitU', 'WORKSPACE', 'INLINE_REDUCTION', 'JOIN_PREMIUM', 'TIME'],
                edit_ops=['replace g partial writes by one complete join on the same g*n grid'],
                edges=['split -> concurrent producers -> whole completion premium -> inline reduction -> time'],
                regime='Independent synthetic one-round suffix. No problem or GEMM data.',
                predicted_delta=dict(units='us', wall='J-W positive; H4<3H2 and H8<7H2 on median common cells',
                                     bytes_pct={f'{parts}/{width}': 100 * ((8 * (1 if parts == 2 else parts) + width)
                                                / (4 * parts) - 1) for parts, width in product(SPLITS, BYTES)},
                                     path='payload only: W=4g, J=8*(1 if fixed else g)+D bytes per output; '
                                          'one winner critical path, not g-1 serial completions'),
                measured_delta=None, evidence=['notes/codex-sign12.md:G1b', 'tools/sign12/join.cpp:exchange,verify'])


def freeze(folder):
    spec = design(folder)
    publish(PLAN, encode(spec), True)
    edit = {key: value for key, value in spec.items() if key not in ('design', 'files', 'staged', 'shards')}
    edit.update(plan=str(PLAN.relative_to(ROOT)), plan_sha256=sha(encode(spec)))
    publish(PROOF, encode(edit), True)


def stage(folder):
    from eval10.release import origin_push
    from perfwave9.stage import snapshot

    pin = git('rev-parse', 'HEAD')
    publication = origin_push('origin/pt/codex-sign12', pin)
    spec = parse(verified(PLAN, pin))
    require(spec == design(DATA / ('join-' + spec['files']['probe.cpp'][:12])), 'changed inputs')
    subprocess.run([acquire.PTQ, 'check-frozen', PLAN], check=True)
    snapshot(folder, pin, [PLAN, acquire.REGISTRY, *(ROOT / name for name in spec['staged'])])
    (folder / 'published.json').write_bytes(encode(publication))
    print(pin, publication['pushed'])


def guard():
    require(not (Path.home() / 'pt-locks/pool/HOLD').exists() and shutil.disk_usage(ROOT).free >= 5 * 2**30,
            'yield: HOLD or low disk')


def run(folder):
    guard()
    publication = parse((ROOT.parent / 'published.json').read_bytes())
    pin = git('rev-parse', 'HEAD')
    age = (datetime.now().astimezone() - datetime.fromisoformat(publication['pushed'])).total_seconds()
    require(pin == publication['revision'] and age >= 62 and not acquire.LEDGER.exists()
            and acquire.check(folder, PLAN)['shards'] == {gpu: commands() for gpu in DEVICES}, 'D13 or stage drift')
    free, before, checks = acquire.admission(DEVICES)
    acquire.ledger('pool', before=before, free=free, checks=checks, started=acquire.utc(), sha256=acquire.digest(PLAN),
                   commit=pin, publication=publication)
    sample = [acquire.PTQ, 'pool-sample', TAG]
    subprocess.run(sample, check=True)
    guard()
    jobs = [subprocess.Popen([acquire.PTQ, 'timed', PLAN, 'pool', gpu, '--', sys.executable, '-B', '-m',
                              'sign12.join', 'locked', folder]) for gpu in DEVICES]
    while any(job.poll() is None for job in jobs):
        subprocess.run(sample, check=False)
        time.sleep(.5)
    codes = [job.wait() for job in jobs]
    ended = acquire.utc()
    subprocess.run(sample, check=True)
    free, after, checks = acquire.admission(DEVICES)
    acquire.ledger('pool-end', ended=ended, after=after, free=free, checks=checks, codes=codes)
    subprocess.run([acquire.PTQ, 'scoreboard'], check=True)
    require(codes == [0, 0], 'failed synthetic; preserve ledger')
    print('finished join1', codes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['freeze', 'stage', 'run', 'locked'])
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    if args.action == 'locked':
        guard()
        acquire.locked(args.folder.resolve(), PLAN)
    else:
        {'freeze': freeze, 'stage': stage, 'run': run}[args.action](args.folder.resolve())
