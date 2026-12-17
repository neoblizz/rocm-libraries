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
from splitx.protocol import DATA, OUT, PANEL, PLAN, SOURCE, command, envelope, placement, plan, read, source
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


def permit(stage, pin):
    require(re.fullmatch('[a-f0-9]{40}', pin) and git('merge-base', pin, PANEL) == PANEL
            and git('merge-base', pin, 'origin/pt/codex-splitx') == pin and git('merge-base', pin, 'HEAD') == pin,
            'need published pin descending from panel')
    for path in (*SOURCE, OUT / 'plan.json', OUT / 'initial.json', OUT / 'devices-v2.json', 'tools/splitx/prepare.py'):
        verified(path, pin)
    build = read(OUT / 'devices-v2.json')
    freeze, capture = None, None
    if stage == 'measure':
        freeze = parse(verified(OUT / 'freeze.json', pin))
        capture = parse(verified(OUT / 'gate.json', pin))
    token = envelope(stage, build, pin, freeze, capture)
    steering = (ROOT / 'sessions/codex-splitx/ORCHESTRATOR.md').read_text()
    for name, revision in token['approved'].items():
        require(re.search(rf'^APPROVED {name} {revision}(?:\s|$)', steering, re.M), f'missing {name} approval')
    save(DATA / f'{stage}.permit-v2.json', token)
    print(stage, pin, sha(encode(token)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('build', 'gate', 'measure'))
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--pin')
    options = parser.parse_args()
    if options.stage == 'build':
        publish(OUT / 'devices-v2.json', encode(inventory()), options.write)
    else:
        permit(options.stage, options.pin)
