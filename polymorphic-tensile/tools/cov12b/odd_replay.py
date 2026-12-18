"""Usage: tools/cover11/cpu.sh python3 -B -m cov12b.odd_replay [--write]. Replay the original gate, no dispatch."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from cover11.coverage import check_gate
from cov12b import aux_control, census, checks, directory, odd_control as control, odd_live
from eval10 import gate
from graph_origami.evidence import parse, require, sha, verified
from perfwave9.panel import compact, save


PIN = 'f87a7e25c81fb59b8fbbe14c86a0cd1bca84b976'
OUT = census.OUT / 'b9g-trace.json'
FILES = {'ready7', 'run.json', 'exit7.json', 'gpu7-0000.json', 'gpu7-0000.out', 'gpu7-0000.err'}


def capture():
    folder = directory.DATA / 'b9gate7'
    require({path.name for path in folder.iterdir()} == FILES, 'unexpected public gate files')
    return {name: (folder / name).read_text() for name in FILES}


def verify(files, record):
    seal = aux_control.seal(control.EDIT, PIN)
    jobs = verified(control.JOBS, PIN)
    frame, registration = control.registered(odd_live.REGISTRATION)
    require(set(files) == FILES and record['run']['commit'] == PIN and record['run']['codes'] == [0]
            and seal['plan'] == registration and seal['jobs'] == sha(jobs)
            and sha(verified(control.PACKETS, PIN)) == seal['packets'] == frame['packets']
            and all(sha(verified(checks.TOOLS / key, PIN)) == digest for key, digest in seal['modules'].items()),
            'different B9 evidence or verifier')
    with TemporaryDirectory() as scratch:
        for name, content in files.items():
            (Path(scratch) / name).write_text(content)
        audited = gate.audit_blind(Path(scratch), sha(jobs), [7], control.JOBS)
    check_gate(frame['rows'], audited, parse(jobs))
    require(record == dict(audited, clocks=record['clocks'], closure=record['closure'])
            and record['closure']['tips'][checks.OWNER] == PIN
            and record['closure']['joint']['components'] == 1 and not any(record['closure']['joint']['hits'].values()),
            'wrong public gradient admission')
    clock = record['clocks']
    before, pool, after = clock['local_pool_local_ns']
    threshold = clock['pushed_s'] + 61
    require(len(clock['local_redirects_s']) == 2 and min(clock['local_redirects_s']) >= threshold
            and max(clock['local_redirects_s']) * 10**9 <= before <= after and pool >= threshold * 10**9,
            'missing D13 witness')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write', action='store_true')
    write = cli.parse_args().write
    data = capture() if write else parse(OUT.read_bytes())
    proof = parse(control.GATE.read_bytes())
    verify(data, proof)
    require(control.recheck(proof['closure']['tips']) == proof['closure'], 'changed dispatch closure')
    save(OUT, compact(data), write)
    print('8/8 untimed', sha(compact(data)))
