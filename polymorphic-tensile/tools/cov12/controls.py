#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12.controls [--preview | --write]. D18 lock fd 8 for --write."""

import argparse
from collections import defaultdict
import fcntl
from math import prod
import os
from pathlib import Path
from unittest.mock import patch

from cover11 import proof
from cov12 import census, d18, equality, eqwire, operands
from eval12 import history, screen
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9 import schedule
from perfwave9.panel import compact, save, uid_number
from sk11 import fresh


TAGS = {'eqf': 'x3f', 'eqs': 'x3s'}
CATALOG = census.OUT / 'eq-aliases.json'
EDIT = ROOT / 'graph/edits/codex-cov12-eq-controls.json'
LOCK = Path.home() / 'pt-locks/sweep12-register.lock'


def path(tag, suffix):
    require(tag in TAGS, 'unknown proof tag')
    return census.OUT / f'{tag}-{suffix}'


def eligible(row):
    rows, cols, depth = (row['cell'][key] for key in 'MNK')
    return ((row['ga'], row['natural'], row['parts'], row['cell']['batch']) == (2, 1, 2, 1)
            and min(rows, cols) >= 32 and depth >= 128 and max(rows, cols, depth) <= 8192
            and rows * cols * depth <= 2**31)


def choose(rows, aliases):
    options = defaultdict(list)
    for row in rows:
        choices = options[row['logic_file']]
        if eligible(row):
            choices.append(row)
    files = sorted(options, key=lambda name: (len(options[name]), name.encode('utf-8')))
    for choices in options.values():
        choices.sort(key=lambda row: (prod(row['cell'][key] for key in 'MNK'), row['id']))

    def assign(offset, bodies, problems):
        if offset == len(files):
            return []
        for row in options[files[offset]]:
            component = aliases[str(uid_number(row['uid']))]
            problem = row['problem']
            if component not in bodies and problem not in problems:
                rest = assign(offset + 1, bodies | {component}, problems | {problem})
                if rest is not None:
                    return [row, *rest]
        return None

    selected = assign(0, set(), set())
    require(selected, 'no complete disjoint C15 assignment; do not redraw')
    return selected, {file: len(options[file]) for file in files}


def frame_for(extension, rows, items, files):
    kernels = {row['uid']: items[row['id']] for row in rows}
    releases = {}
    for row in rows:
        header = files[row['logic_file']]['header']
        name = row['release']
        if name not in releases:
            releases[name] = dict(images=eqwire.images(eqwire.releases.folder(name)), tables={})
        releases[name]['tables'][header['prefix']] = header
    frame = dict(rows=rows, kernels=kernels, releases=releases, extension=extension, abi=eqwire.ABIS[extension])
    eqwire.check(frame)
    return frame


def cpu(frame):
    require(Path('/dev/dxg').samefile('/dev/null'), 'run masked')
    with patch.multiple(proof, census=eqwire, wire=eqwire, releases=eqwire.releases):
        raw = proof.cpu_pack(frame)
    text = raw.decode('ascii')
    bound = eqwire.bind(frame, text)
    helpers = schedule.helpers(frame, text, releases={name: eqwire.releases.folder(name) for name in frame['releases']})
    source = eqwire.DATA / (frame['extension'] + '-src')
    packer, binary, library = (source / 'receipt').read_text().splitlines()
    require(sha((source / 'pack.cpp').read_bytes()) == packer and sha((source / 'pack').read_bytes()) == binary
            and sha((eqwire.releases.GENERATOR / 'tensilelite/libtensilelite-host.so').read_bytes()) == library,
            'incorrect CPU packer or host')
    return raw, dict(inputs=sha(eqwire.pack_input(frame)), packets=sha(raw), bound=sha(compact(bound)),
                     helpers=helpers, pack_source=packer, pack=binary, host=library)


def register(revisions):
    original = verified(equality.OUT, d18.PRIOR)
    screened = parse(original)
    directory = equality.directory()
    blocked, entries, _, closure = d18.close(directory, revisions)
    files, probes, leads = equality.scan(directory, blocked)
    allowed = {case for entry in screened['files'].values() for case in entry['accepted']}
    require({row['id'] for row, _ in leads} <= allowed and probes == screened['inputs']['selectors'],
            'changed C15 screen or selectors')
    rows, counts = choose([row for row, _ in leads], screen.components(entries))
    require(len(rows) == 7, 'no longer seven possible files')
    closure['joint'] = history.check(rows, blocked, entries)
    fresh.include(blocked, rows)
    fresh.close(blocked, entries)
    closure['including_controls'] = history.digest({key: blocked[key] for key in fresh.packets.KEYS})
    receipt = dict(screen=sha(original), cut=d18.PRIOR, model=census.MODEL, selectors=probes, choices=counts,
                   order=[row['id'] for row in rows], tested=sha(compact(files)), leads=sha(compact(leads)),
                   modules={name: sha(Path(__file__).with_name(name).read_bytes()) for name in
                            ('controls.py', 'eqwire.py', 'd18.py', 'plain.patch', 'prepare.sh', 'equality.py')},
                   p1={name: sha(verified(name, census.MODEL)) for name in
                       ('tools/model12/pricing.py', 'graph/pricing/mi300x.json')})
    result = {CATALOG: compact(operands.catalog(directory))}
    for tag, extension in TAGS.items():
        part = [row for row in rows if row['wire'] == extension]
        frame = frame_for(extension, part, {row['id']: item for row, item in leads}, files)
        raw, local = cpu(frame)
        frame.update(schema='cov12/exposed/1', cohort=tag, closure=closure, inputs=receipt, cpu=local,
                     files={row['logic_file']: files[row['logic_file']] for row in part},
                     role='D18 builder controls only. Exclude all identities and problems. No timing or score.')
        result[path(tag, 'plan.json')] = compact(frame)
        result[path(tag, 'packets.tsv')] = raw
    edit = dict(schema='cov12/guard/1', id='codex-cov12-eq-controls', regime='gfx942 304 CU 750 W USO=1 X3 Equality',
                nodes=['GlobalSplitU', 'GRID_FILL', 'WORKSPACE', 'POSTGSU', 'TIME'], structural_changes=[],
                ops=['protected GA2 1->2', 'expose one proof per exact table; never time'],
                edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'],
                graph_path='Equality -> S strict GSU1 -> T same UID GSU2 + PostGSU -> GA2-other F0, zero alongside',
                predicted_delta='100*(Origami_F0(T)/Origami_F0(S)-1) after gate; no timing of proofs',
                measured_delta=None, evidence=dict(files={str(file.relative_to(ROOT)): sha(raw)
                                                         for file, raw in result.items()}, inputs=receipt))
    result[EDIT] = encode(edit)
    return result


def recheck(revisions):
    own, rows = {}, []
    for tag in TAGS:
        plan = path(tag, 'plan.json')
        raw = verified(plan, revisions[d18.OWNER])
        own[str(plan.relative_to(ROOT.parent))] = sha(raw)
        rows.extend(parse(raw)['rows'])
    blocked, entries, _, proof = d18.close(equality.directory(), revisions, own_plans=own)
    proof['joint'] = history.check(rows, blocked, entries)
    require(sha(verified(CATALOG, revisions[d18.OWNER])) == proof['additions']['sha256'], 'different catalog')
    return proof


def locked():
    require(os.path.samefile(8, LOCK), 'expected D18 workstation lock on fd 8')
    fcntl.flock(8, fcntl.LOCK_EX | fcntl.LOCK_NB)
    require(git('rev-parse', 'HEAD') == git('rev-parse', 'origin/pt/' + d18.OWNER), 'not at remote cut')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    for option in ('write', 'preview', 'live'):
        group.add_argument('--' + option, action='store_true')
    args = parser.parse_args()
    if args.write:
        locked()
    if args.live:
        print(compact(recheck(d18.tips())).decode(), end='')
    else:
        cut = d18.tips() if args.write or args.preview else parse(path('eqf', 'plan.json').read_bytes())['closure']['tips']
        bundle = register(cut)
        for file, raw in bundle.items():
            if not args.preview:
                save(file, raw, args.write)
            print(file.name, sha(raw), len(raw))
            if file.name.endswith('-plan.json'):
                for row in parse(raw)['rows']:
                    print(row['release'], row['id'], row['problem'], census.partition(row['logic_file'])['digit'])
