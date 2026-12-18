#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12b.aux_veto [--write]. Preserve a rejection, never admit it."""

import argparse
from math import fsum
from struct import pack, unpack
import subprocess

from cov12b import aux_archive, aux_control as control, census, directory
from graph_origami.evidence import parse, require, sha, verified
from perfwave9 import trace
from perfwave9.panel import compact, save


OUT = census.OUT / 'b6e-veto.json'


def operand(index, first):
    bits = index ^ (13579 if first else 24680)
    bits ^= bits >> 16
    bits = bits * 0x7feb352d & 0xffffffff
    bits ^= bits >> 15
    bits = bits * 0x846ca68b & 0xffffffff
    bits ^= bits >> 16
    value = ((bits >> 16) - 32768) * 2.**(bits % 10 - 23) * (1 if first else -1)
    return unpack('<e', pack('<e', value))[0]


def columns():
    right = [operand(index, False) for index in range(320)]
    pre = [fsum(operand(row * 320 + index, True) * rhs for index, rhs in enumerate(right)) - 3 / 64 for row in range(128)]
    samples = range(0, 128 * 128, 256)
    require({pos % 128 for pos in samples} == {0} and pre[0] < 0 < max(pre), 'different sentinel geometry')
    bits, = unpack('<H', pack('<e', pre[0]))
    digest = 0
    for pos in samples:
        digest ^= ((((bits << 16) ^ pos) * (pos + 1)) ^ (pos * (pos + 1))) & 0xffffffff
    return dict(positive_rows=sum(value > 0 for value in pre), negative_rows=sum(value < 0 for value in pre),
                count=len(samples), sampled_rows=[0], reference_E=pre[0], half_E_bits=bits, D=0, digest=digest)


def clocks(name):
    log = directory.DATA / (name + '-run.log')
    line, = [line for line in log.read_text().splitlines() if line.startswith('clocks ')]
    pushed, before, pool, after = map(int, line.split()[1:])
    opened = [int(subprocess.check_output(['stat', '-c', '%W', log.with_suffix(suffix)])) for suffix in ('.log', '.err')]
    require(min(opened) >= pushed + 61 and max(opened) * 10**9 <= before <= after and pool >= (pushed + 61) * 10**9,
            'D13 dispatch boundary not established')
    return dict(pushed_s=pushed, local_redirects_s=opened, local_pool_local_ns=[before, pool, after])


def capture():
    folder = directory.DATA / 'b6gate7'
    require((folder / 'ready7').is_file() and not (folder / 'abort').exists() and len(list(folder.glob('*.out'))) == 2,
            'wrong worker set')
    batches = []
    for path in sorted(folder.glob('*.out')):
        require(not path.with_suffix('.err').read_bytes(), 'unexpected stderr')
        batches.append(dict(record=parse(path.with_suffix('.json').read_bytes()), transcript=path.read_text()))
    return dict(run=parse((folder / 'run.json').read_bytes()), exit=parse((folder / 'exit7.json').read_bytes()),
                closure=parse((directory.DATA / 'b6gate7-d18.json').read_bytes()), batches=batches, clocks=clocks('b6'))


def reject(evidence):
    pin = aux_archive.PIN
    jobs = verified(control.JOBS, pin)
    run = evidence['run']
    trace.metadata([run['before'], run['after']])
    require(run['codes'] == [0] and run['commit'] == pin and control.seal(control.EDIT, pin)['jobs'] == sha(jobs)
            == run['jobs_sha256'] and evidence['exit'] == dict(gpu=7, batches=2, kfd_idle=True), 'not B6a')
    require(compact(control.recheck(evidence['closure']['tips'])) == compact(evidence['closure']), 'different D18')
    checks = {}
    for case, item in zip(control.CONTROLS, evidence['batches'], strict=True):
        batch, raw = item['record'], item['transcript']
        job = parse(jobs)['jobs'][case]
        require(batch['gpu'] == 7 and batch['cases'] == batch['attempted'] == batch['completed'] == [case]
                and batch['returncode'] == 0 and not batch['replicate'] and batch['release'] == job['release']
                and batch['stdout_sha256'] == sha(raw.encode()) and batch['stderr_sha256'] == sha(b''), 'batch mismatch')
        lines = iter(raw.splitlines())
        require(next(lines) == 'DEVICE gfx942 304 70226015 70226015 2100000', 'different device')
        checks[case] = trace.validate(lines, job, timed=False)
        require(not checks[case]['pairs'] and next(lines, None) is None, 'unplanned tail')
    reference = columns()
    half, fp8 = control.CONTROLS
    failure = [0, reference['digest']] * 2
    for case, result in checks.items():
        for arm in 'ST':
            for pattern, item in enumerate(result['gates'][arm]):
                require(item == failure if case == half and pattern == 2 else item[0] == 8 and len(item) == 2,
                        'not the original B6 veto')
    require(checks[half]['failed'] == ['S', 'T'] and not checks[fp8]['failed'], 'different gate failures')
    return dict(schema='cov12b/veto/1', admitted=False, checks=checks, cpu_columns=reference, evidence=evidence)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write', action='store_true')
    write = cli.parse_args().write
    veto = reject(capture() if write else parse(OUT.read_bytes())['evidence'])
    save(OUT, compact(veto), write)
    print('REJECT', sha(compact(veto)), veto['cpu_columns'])
