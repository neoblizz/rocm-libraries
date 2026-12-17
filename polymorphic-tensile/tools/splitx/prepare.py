#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitx.prepare {build,gate,measure} [--write | --pin PIN]."""

import argparse
from collections import defaultdict
import re
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path

from codex_review_library import LLVM, read as deserialize, unbundle
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from splitx.collect import save, verify_files
from splitx.audit import ADJUSTED, TARGET, assemble, folder, published, timing_cases
from splitx.protocol import (AMENDMENT, DATA, OUT, PANEL, PLAN, SOURCE, approval_time, command, envelope,
                             placement, plan, read, source, utc)
from splitx.register import BASE, LIB, LOCAL, REVIEW, blob


def inventory():
    frame = plan()
    result = dict(plan_sha256=PLAN, sources=source(), lanes=placement(frame), executables={},
                  artifacts={}, text_clusters={}, post_symbols={}, prior_local_bf16={})
    for arch, panel in frame['panels'].items():
        result['executables'][arch] = sha((DATA / ('probe2-' + arch)).read_bytes())
        result['artifacts'][arch] = sha(encode({name: panel[name] for name in ('images', 'libraries')}))
        folder = LIB if arch == LOCAL else DATA / arch
        table = next(name for name in panel['images'] if '_Contraction_' in name and name.endswith('.dat.zlib'))
        records = {entry['index']: entry for entry in deserialize(folder / table)['solutions']}
        groups = defaultdict(list)
        for details in panel['kernels'].values():
            index = details['recipe']['index']
            size = records[index]['sizeMapping']
            require(sha(encode(size)) == details['mapping_sha256'] and size['globalSplitUPGR'] == 16,
                    'post split family mismatch')
            groups[details['abi']['text_sha256']].append(index)
        result['text_clusters'][arch] = groups
        helper = folder / f'Kernels.so-000-{arch}.hsaco'
        metadata = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', helper], text=True)
        names = {command(frame, row)[8] for row in frame['rows'] if row['arch'] == arch}
        require(len(names) == 2, 'g2 and g4 conversion expected')
        for name in names:
            require(sum(line.split() == ['.name:', name] for line in metadata.splitlines()) == 1,
                    'wrong conversion helper')
        result['post_symbols'][arch] = {name: sha(name.encode()) for name in names}
        if arch != LOCAL:
            continue
        history = subprocess.check_output(['python3', '-B', '-', '--keys', '--release', LIB],
                                          input=blob(REVIEW, 'tools/codex_review_history6.py'))
        require(sha(history) == frame['exposure']['review_keys_sha256'], 'wrong release history')
        indices = set(parse(history)[arch]['indices'])
        prior = {item['index'] for item in parse(verified('graph/origami/fresh.json', BASE))['attempts']}
        mapping = deserialize(folder / f'TensileLiteLibrary_lazy_{arch}_Mapping.dat.zlib')
        prefixes = {mapping[max(key for key in mapping if key <= index)] for index in indices | prior}
        for prefix in sorted(prefixes):
            old = [rec for rec in deserialize(folder / (prefix + '.dat.zlib'))['solutions']
                   if rec['index'] in indices | prior and rec['problemType']['aType'] == 'BFloat16']
            if not old:
                continue
            with TemporaryDirectory() as directory:
                bodies = unbundle(folder / (prefix + '.co'), 1201, Path(directory))
            for rec in old:
                digest = sha(bodies[rec['kernelName']])
                require(digest not in groups, 'reused prior local BF16 code')
                result['prior_local_bf16'][str(rec['index'])] = digest
    verify_files('local', frame['panels'][LOCAL], result)
    return result


def decision(steering, pin, published_at):
    line = f'APPROVED freeze {pin}'
    matches = list(re.finditer(rf'^{line}(?:[ \t][^\n]*)?\nissued (\S+)[^\n]*$', steering, re.M))
    require(len(matches) == 1 and published_at <= approval_time(matches[0][1]), 'need one dated approval after freeze')
    return dict(approval_sha256=sha(line.encode()), lines_sha256=sha(matches[0][0].encode()), clock='workstation',
                issued_utc=matches[0][1], created_utc=utc())


def permit(stage, pin, track):
    require(re.fullmatch('[a-f0-9]{40}', pin) and git('merge-base', pin, PANEL) == PANEL
            and git('merge-base', pin, 'origin/pt/codex-splitx') == pin and git('merge-base', pin, 'HEAD') == pin,
            'need published pin descending from panel')
    build_path = OUT / ('devices-staged.json' if stage == 'measure' else 'devices-v2.json')
    for path in (*SOURCE, OUT / 'plan.json', OUT / 'initial.json', build_path, 'tools/splitx/prepare.py'):
        verified(path, pin)
    build = read(build_path)
    freeze, capture, stamp = None, None, None
    steering = (ROOT / 'sessions/codex-splitx/ORCHESTRATOR.md').read_text()
    if stage == 'measure':
        freeze = parse(verified(folder(track) / 'freeze.json', pin))
        capture = assemble('gate', freeze['gate_pin'], track=track)
        verified(folder(track) / 'gate.json', pin)
        require(timing_cases(plan(), capture, freeze, track), 'empty timing frame')
        published(ADJUSTED, AMENDMENT)
        stamp = decision(steering, pin, published(pin, freeze['gate_pin']))
    else:
        require(pin == ADJUSTED, 'use approved B3 checkout for gate')
    token = envelope(stage, build, pin, freeze, capture, stamp)
    for name, revision in token['approved'].items():
        require(re.search(rf'^APPROVED {name} {revision}(?:\s|$)', steering, re.M), f'missing {name} approval')
    if stage == 'measure':
        save(folder(track) / 'permit.json', token)
    else:
        save(DATA / f'{stage}.permit-v2.json', token)
    print(stage, pin, sha(encode(token)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('build', 'gate', 'measure'))
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--pin')
    parser.add_argument('--track', choices=TARGET, default='L')
    options = parser.parse_args()
    if options.stage == 'build':
        timed = inventory()
        previous = parse(verified(OUT / 'devices-v2.json', ADJUSTED))
        require(encode(timed | dict(sources=previous['sources'])) == encode(previous)
                and timed['sources']['tools/splitx/probe.cpp'] == previous['sources']['tools/splitx/probe.cpp'],
                'gate artifacts changed')
        publish(OUT / 'devices-staged.json', encode(timed), options.write)
    else:
        permit(options.stage, options.pin, options.track)
