#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.read [--write] [--ledger] [--cached] [--partial]."""

import argparse
from collections import Counter, defaultdict
from collections.abc import Callable
from contextlib import redirect_stdout
from dataclasses import dataclass
from functools import lru_cache
import io
from pathlib import Path
import runpy

from add11 import attribution, reader
from attr11 import physics
from attr11.common import DATA, FROZEN, METRICS, OUT, PANELS, subset
from ga3_10 import clock_read, clock_run
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact
from perfwave9.worker import LEDGER, PTQ, digest


PIN = 'c5c4bde745e03a788bec5b0c776e41e34a05fb21'
RUNNER = '399a0cace095f47f033bd4580db52bfe5018c393'
PILOT = 'L4-R-0000-0008-1'


@dataclass(frozen=True, eq=False)
class Series:
    data: Path
    out: Path
    frozen: Path
    pin: str
    runner: str
    tag: str
    panels: dict
    subset: Callable
    cutoff: Callable | None = None
    keep_clock_visits: bool = False
    amended_sources: Callable | None = None

    @property
    def runs(self):
        return self.data / 'runs'

    @lru_cache(maxsize=6)
    def tasks(self, panel):
        record = parse(verified(self.frozen, self.pin))
        raw = (self.data / f'{panel}-jobs.json').read_bytes()
        require(sha(raw) == record['predicted_delta'][panel]['jobs_sha256'], 'wrong jobs')
        return parse(raw)


FIRST = Series(DATA, OUT, FROZEN, PIN, RUNNER, 'attr11', PANELS, subset)


def controls(directory, gpu, kind):
    if kind != 'C':
        result = attribution.control(directory, gpu, METRICS[kind])
        ratios = [physics.fabric(kind, sample['counts']) / sample['size'] for sample in result['copy_controls']]
        result.update(bytes_over_copy=ratios, bytes_ok=all(abs(ratio - 1) <= .05 for ratio in ratios))
        return result
    proof = digest(directory / f'{gpu}-control/receipt.json')
    try:
        result = clock_read.calibrate(directory, gpu)
    except ValueError as error:
        if str(error) not in ('invalid offset control or busy counts', 'invalid control counters'):
            raise
        return dict(receipt=proof, supported=False, refused=str(error))
    return dict(receipt=proof, **{key: result[key] for key in ('supported', 'offsets', 'validation', 'exceptions')})


def observe(directory, gpu, kind, case, job, control, keep_clock_visits=False):
    proof, lines, rows = reader.read_case(directory, gpu, case, job, METRICS[kind])
    grids = reader.witness(lines, job)
    if kind == 'C':
        for row in rows:
            row['counts'].insert(0, sum(row['counts'][16:24]))
    visits, errors = reader.visits(lines, rows, case, grids)
    require(len(visits) == 6 and {tuple(visit.keys()) for visit in visits} ==
            {tuple(key for arm in pair for key in ([arm, arm + 'p'] if len(grids[arm]) == 2 else [arm]))
             for pair in ('ST', 'TS')}, 'stage sequence')
    if kind == 'C':
        visits = [{arm: physics.clock_sample(values, grids[arm[0]][len(arm) - 1], control)
                   for arm, values in pair.items()} for pair in visits]
        require(len(errors) == sum('waves' in sample[-1] for visit in visits for sample in visit.values()),
                'wave guards disagree')
        metrics = physics.clock_terms(visits)
        if keep_clock_visits:
            metrics.update(visits=visits, grids=grids)
        flags = {key: Counter(flag for visit in visits for flag in visit[key][-1]) for key in visits[0]}
        metrics.update(refused=flags)
    else:
        errors.extend(physics.size_errors(kind, visits))
        metrics = {} if errors else physics.traffic_terms(kind, visits, control['bytes_ok'])
    return dict(case=case, gpu=gpu, receipt=proof, invalid=errors, **metrics)


def check_chunk(series, name):
    mode = name.rsplit('-', 1)[0]
    panel, kind, *_ = mode.split('-')
    directory = series.runs / name / 'result'
    jobs = series.subset(series.tasks(panel), mode)
    meta, assignment = reader.audit(directory, series.frozen, jobs, mode, jobs, series.tag + '-' + mode, series.pin)
    start = meta['start']
    require(start['commit'] == (series.pin if name == PILOT else series.runner) and start['experiment'] == series.tag
            and start['rocm'] == '7.2.0' and meta['elapsed_s'] < 300 and start['jobs_sha256'] ==
            digest(series.data / f'{panel}-jobs.json') and assignment.keys() == jobs.keys(), 'run provenance')
    expected = f"finished {mode} {start['jobs_sha256'][:12]} {len(jobs)} {meta['end']['codes']}"
    transcript = (directory.parent / 'worker.log').read_bytes()
    require(expected.encode() in transcript.splitlines() and (directory.parent / 'status').read_text().strip() == '0',
            'controller or summary failure')
    if kind == 'C':
        require((directory / 'pmc.yaml').read_text() == clock_run.SCHEMA, 'clock definitions drift')
    calibration = {gpu: controls(directory, gpu, kind) for gpu in start['gpus']}
    rows = [dict(observe(directory, assignment[case], kind, case, job, calibration[assignment[case]],
                         series.keep_clock_visits), run=name)
            for case, job in jobs.items()]
    receipt = dict(run=name, metadata=meta, worker_sha256=sha(transcript), use_sha256=digest(directory / 'use.jsonl'),
                   controls=calibration, invalid=len([row for row in rows if row['invalid']]))
    print(name, len(rows), 'invalid', receipt['invalid'], 'seconds', round(meta['elapsed_s'], 1),
          'controls', Counter(item['supported' if kind == 'C' else 'bytes_ok'] for item in calibration.values()),
          flush=True)
    return dict(receipt=receipt, rows=rows)


def chunk(series, name, cached):
    cache = series.runs / name / 'checked.json'
    version = [series.runner, digest(series.frozen), digest(Path(__file__)), digest(Path(physics.__file__))]
    if cached and cache.exists():
        prior = parse(cache.read_bytes())
        if prior['version'] == version:
            return prior
    result = check_chunk(series, name)
    cache.write_bytes(compact(dict(result, version=version)))
    return result


def ingest(series, names):
    add = runpy.run_path(str(PTQ))['main']
    seen = {compact(parse(line)) for line in LEDGER.read_bytes().splitlines()}
    count = 0
    for name in names:
        ledger = series.runs / name / 'result/ledger.jsonl'
        if not ledger.exists():
            continue
        for line in ledger.read_bytes().splitlines():
            record = parse(line)
            key = compact(record)
            if key in seen:
                continue
            require(record['tranche'] == series.tag + '-' + name.rsplit('-', 1)[0] and record['kind'] in
                    ('timed-start', 'timed-exit', 'pool-sample'), 'wrong ledger event')
            with redirect_stdout(io.StringIO()):
                require(add(['ledger-add', line.decode()]) == 0, 'PTQ ingestion')
            seen.add(key)
            count += 1
    print('imported via ptq', count)


def failures(series, completed):
    failed = []
    for run in sorted(series.runs.glob('*/status')):
        name, folder = run.parent.name, run.parent / 'result'
        if name in completed or run.read_text().strip() == '0':
            continue
        record = dict(run=name, worker_sha256=digest(run.parent / 'worker.log'), released=False)
        if (folder / 'release.json').exists():
            require(series.cutoff is not None and (folder / 'ledger.jsonl').is_file(), 'partial acquisition')
            record.update(series.cutoff(folder, record))
        else:
            require(not list(folder.glob('*-pw11-*')) and not list(folder.glob('*-sk11-*')), 'partial acquisition')
        if (folder / 'ledger.jsonl').exists():
            record.update(start=parse((folder / 'start.json').read_bytes()), end=parse((folder / 'end.json').read_bytes()),
                          ledger_sha256=digest(folder / 'ledger.jsonl'))
        elif (folder / 'start.json').exists():
            require({path.name for path in folder.iterdir()} == {'start.json'} and
                    b'unknown KFD ownership' in (run.parent / 'worker.log').read_bytes(), 'unknown preflight failure')
            record.update(start=parse((folder / 'start.json').read_bytes()), refused='initial pool sample')
        failed.append(record)
    return failed


def export(path, records, write):
    raw = b''.join(map(compact, records))
    require(len(raw) < 5_000_000, 'oversized export')
    if write and not path.exists():
        path.write_bytes(raw)
    elif write and path.name in ('runs.jsonl', 'attempts.jsonl'):
        before = path.read_bytes()
        require(raw.startswith(before) or (path.name == 'attempts.jsonl' and
                set(before.splitlines()) <= set(raw.splitlines())), 'changed earlier receipt')
        path.write_bytes(raw)
    require(raw == path.read_bytes(), 'replay drift: ' + path.name)
    print(path.name, len(records), len(raw), sha(raw)[:12])


def replay(args, series=FIRST):
    record = parse(verified(series.frozen, series.pin))
    for path, expected in record['peers'].items():
        require(digest(series.data / 'v1/peer' / path) == expected, 'peer code drift')
    if series is FIRST:
        require(digest(ROOT / 'tools/attr11/run.py') == parse(verified(OUT / 'ledger-read.json', RUNNER))['runner'],
                'amendment drift')
    else:
        sources = series.amended_sources(record) if series.amended_sources else record['staged']
        require(all(digest(ROOT / name) == expected for name, expected in sources.items()), 'staged drift')
    git('merge-base', '--is-ancestor', series.runner, 'origin/pt/codex-attr11')
    rows, receipts, names = defaultdict(list), [], []
    for entry in (series.data / 'complete.tsv').read_text().splitlines():
        mode, name = entry.split()
        panel, kind, low, high = mode.split('-')
        group = rows[panel, kind]
        require(mode == name.rsplit('-', 1)[0] and len(group) == int(low), 'duplicated or missing range')
        result = chunk(series, name, args.cached)
        require([item['case'] for item in result['rows']] == series.tasks(panel)['order'][int(low):int(high)], 'wrong IDs')
        group.extend(result['rows'])
        receipts.append(result['receipt'])
        names.append(name)
    failed = failures(series, names)
    for panel, expected in series.panels.items():
        for kind in record['predicted_delta'][panel]['passes']:
            observed = rows[panel, kind]
            if len(observed) == expected:
                export(series.out / f'{panel.lower()}-{kind.lower()}.jsonl', observed, args.write)
            else:
                require(args.partial, f'incomplete {panel}/{kind}: {len(observed)} of {expected}')
    export(series.out / 'runs.jsonl', receipts, args.write)
    export(series.out / 'attempts.jsonl', failed, args.write)
    if args.ledger:
        ingest(series, names + [item['run'] for item in failed])


def main(series, description):
    parser = argparse.ArgumentParser(description=description)
    for option in ('partial', 'cached', 'write', 'ledger'):
        parser.add_argument('--' + option, action='store_true')
    replay(parser.parse_args(), series)


if __name__ == '__main__':
    main(FIRST, __doc__)
