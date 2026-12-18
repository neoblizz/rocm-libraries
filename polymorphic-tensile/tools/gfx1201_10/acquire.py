#!/usr/bin/env python3
"""Usage: from gfx1201_10.acquire import Batch, execute. Sealed follow-up chunks on the local lock."""

import argparse
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
import fcntl
import json
from pathlib import Path
import subprocess
import sys
import time

from gfx1201_axis.frame import line
from gfx1201_axis.worker import LOCK, PTQ
from gfx1201_9.panel import LEDGERS, json_lines, read_lines
from gfx1201_9.worker import now
from gfx1201_10.audit import cover
from gfx1201_10.panel import SESSION
from gfx1201_10.worker import checked, checked_snapshot, idle, steering
from graph_origami.evidence import git, parse, require, sha, unique, verified


def log(kind, revision, message, **fields):
    row = dict(session=SESSION, kind='gfx1201_10_' + kind, forecast_commit=revision, summary=message, **fields)
    subprocess.run([PTQ, 'ledger-add', json.dumps(row, allow_nan=False)], check=True)


def revision(path, live):
    checked(path)
    seal = git('log', '-1', '--format=%H', '--', str(path))
    verified(path, seal)
    verified(Path(__file__), seal)
    if live:
        git('merge-base', '--is-ancestor', seal, 'origin/pt/' + SESSION)
    return seal


@dataclass
class Batch:
    folder: Path
    data: Path
    seal: str
    forecast: str
    protocol: str
    order: list
    launch: Callable
    validate: Callable

    @property
    def chunks(self):
        path = self.folder / 'chunks.jsonl'
        return read_lines(path) if path.exists() else []

    def audit(self):
        path = self.folder / 'receipts.jsonl'
        records = read_lines(path) if path.exists() else []
        require([(row['run'], row['id']) for row in records] == self.order[:len(records)], 'order or barrier')
        kinds = {'gfx1201_10_' + run for run, _ in self.order}
        with (LEDGERS / 'ledger.jsonl').open('rb') as stream:
            logged = unique((entry['chunk'], entry) for raw in stream if SESSION.encode() in raw
                            for entry in [parse(raw)] if entry.get('session') == SESSION and entry['kind'] in kinds)
        chunks = self.chunks
        cover(records, chunks, logged)
        for commit in {chunk['commit'] for chunk in chunks}:
            git('merge-base', '--is-ancestor', self.seal, commit)
            git('merge-base', '--is-ancestor', commit, 'HEAD')
        previous = int(git('show', '-s', '--format=%ct', self.seal))
        by_chunk = {meta['chunk']: meta for meta in chunks}
        for meta in chunks:
            entry = logged[meta['chunk']]
            require(meta['release_commit'] == self.seal and meta['protocol'] == self.protocol
                    and entry['forecast_commit'] == self.forecast and entry['kind'] == 'gfx1201_10_' + meta['run'],
                    'wrong release or ledger attribution')
        for row in records:
            end = datetime.fromisoformat(by_chunk[row['chunk']]['at']).timestamp() + 1
            require(previous < row['t0'] and row['dt'] > 0 and row['t0'] + row['dt'] < end, 'receipt chronology')
            previous = row['t0'] + row['dt'] - 1e-5
            self.validate(row)
        return records

    def collect(self, batch, expected):
        offset = len(self.audit())
        todo = self.order[offset:offset + batch]
        if not todo:
            return
        phase = todo[0][0]
        label = f'{phase}-{time.time_ns()}'
        initial = idle(label + '-start')
        require(steering() == expected, 'review steering')
        directory = self.data / phase
        directory.mkdir(exist_ok=True, parents=True)
        self.folder.mkdir(exist_ok=True, parents=True)
        group = []
        with (self.folder / 'receipts.jsonl').open('a') as stream:
            started = time.monotonic()
            for run, key in todo:
                if run != phase or steering() != expected or time.monotonic() - started > 180:
                    break
                row = dict(chunk=label, run=run, **self.launch(directory, key))
                stream.write(line(row))
                stream.flush()
                require(row['id'] == key and row['rc'] == 0 and row['status'] == 'ok', 'refused launch')
                self.validate(row)
                group.append(row)
        final = checked_snapshot(label + '-end')
        require(group, 'no launch')
        return dict(chunk=label, run=phase, first=group[0]['id'], last=group[-1]['id'], initial=initial, final=final,
                    statuses=Counter(row['status'] for row in group), receipts_sha256=sha(json_lines(group)),
                    passed_postcheck=True, steering=expected, release_commit=self.seal, protocol=self.protocol)


def execute(module, prepare):
    parser = argparse.ArgumentParser(description=module)
    parser.add_argument('action', choices=('audit', 'run', '_locked'))
    parser.add_argument('--expected')
    parser.add_argument('--batch', type=int, default=12, choices=range(1, 25))
    args = parser.parse_args()
    if args.action == '_locked':
        started, wall = time.monotonic(), time.time()
        descriptors = [int(entry.name) for entry in Path('/proc/self/fd').iterdir()
                       if entry.resolve() == Path.home() / 'pt-locks/gpu-local.lock']
        require(len(descriptors) == 1 and args.expected == steering(), 'lock or steering changed')
        fcntl.flock(descriptors[0], fcntl.LOCK_EX | fcntl.LOCK_NB)
        current = prepare(True)
        meta = current.collect(args.batch, args.expected)
        if meta:
            meta.update(at=now(), commit=git('rev-parse', 'HEAD'), lock_s=round(time.monotonic() - started, 3),
                        wall_s=round(time.time() - wall, 3))
            require(0 < meta['lock_s'] < 300 and meta['wall_s'] > 0, 'review elapsed time')
            with (current.folder / 'chunks.jsonl').open('a') as output:
                output.write(line(meta))
            message = f"{meta['run']} {meta['first']}..{meta['last']} {meta['statuses']['ok']} gated, " \
                      f"{meta['lock_s']}s monotonic / {meta['wall_s']}s wall"
            log(meta['run'], current.forecast, message, **meta)
            print(message, flush=True)
        return
    expected = steering()
    current = prepare(False)
    count = len(current.audit())
    print(f'{count}/{len(current.order)} sealed', flush=True)
    if args.action == 'audit':
        return
    while count < len(current.order):
        require(steering() == expected, 'review steering')
        subprocess.run([LOCK, '-w', '120', sys.executable, '-B', '-m', module, '_locked', '--expected', expected,
                        '--batch', str(args.batch)], check=True)
        count = sum(meta['statuses']['ok'] for meta in current.chunks)
        if count < len(current.order):
            time.sleep(3)
    require(len(current.audit()) == len(current.order), 'incomplete campaign')
