#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12b.oracle_replay [--write]. Replay original blind batches."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from cov12b import aux_control as control, aux_veto, census, directory, oracle
from eval10 import gate
from graph_origami.evidence import parse, require, sha, verified
from perfwave9.panel import compact, save


PIN = '81f56a118c94203d826111308f8a07654e04d8b6'
OUT = census.OUT / 'b7e-trace.json'
FILES = {'ready7', 'run.json', 'exit7.json'} | {f'gpu7-{number:04}.{suffix}'
         for number in range(2) for suffix in ('json', 'out', 'err')}
STOPS = {'pre-admission': 'requested devices not free', 'idleveto': 'GPU not idle', 'no-gpus': 'unknown KFD ownership'}


def capture():
    base = directory.DATA
    folder = base / 'b7gate7'
    require({path.name for path in folder.iterdir()} == FILES, 'unexpected gate files')
    stops = []
    for name, reason in STOPS.items():
        path = base / ('b7-' + name)
        log = (path / 'b7-run.err').read_bytes()
        require(reason.encode() in log and not list(path.glob('b7gate7/gpu*')), 'unexpected earlier GPU batch')
        record = dict(reason=reason, stderr_sha256=sha(log), d18=sha((path / 'b7gate7-d18.json').read_bytes()))
        if name == 'idleveto':
            require({file.name for file in (path / 'b7gate7').iterdir()} == {'abort', 'run.json'}, 'not an idle veto')
            record['abort'] = parse((path / 'b7gate7/run.json').read_bytes())
        stops.append(record)
    return dict(prior_to_any_batch=stops, files={name: (folder / name).read_text() for name in FILES})


def verify(data, record):
    require(data['files'].keys() == FILES and [item['reason'] for item in data['prior_to_any_batch']] == list(STOPS.values()),
            'wrong B7 evidence')
    seal = control.seal(oracle.EDIT, PIN)
    digest = sha(verified(oracle.JOBS, PIN))
    abort = data['prior_to_any_batch'][1]['abort']
    require(digest == seal['jobs'] == abort['jobs_sha256'] and abort['codes'] != [0] and
            record['run']['commit'] == abort['commit'] == PIN, 'wrong dispatch')
    with TemporaryDirectory() as scratch:
        for name, content in data['files'].items():
            (Path(scratch) / name).write_text(content)
        audited = gate.audit_blind(Path(scratch), digest, [7], oracle.JOBS)
    oracle.verify_checks(audited, parse(verified(aux_veto.OUT, oracle.VETO)))
    clock = record['clocks']
    before, pool, after = clock['local_pool_local_ns']
    pushed = clock['pushed_s']
    require(min(clock['local_redirects_s']) >= pushed + 61 and max(clock['local_redirects_s']) * 10**9 <= before <= after
            and pool >= (pushed + 61) * 10**9, 'missing publication margin')
    require(compact(dict(audited, closure=control.recheck(record['closure']['tips']), clocks=clock)) == compact(record),
            'different blind outcome or reclosure')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write', action='store_true')
    write = cli.parse_args().write
    evidence = capture() if write else parse(OUT.read_bytes())
    verify(evidence, parse(oracle.GATE.read_bytes()))
    save(OUT, compact(evidence), write)
    print('16/16 untimed', sha(compact(evidence)))
