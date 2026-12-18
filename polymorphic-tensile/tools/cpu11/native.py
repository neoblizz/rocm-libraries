#!/usr/bin/env python3
"""Usage: tools/cpu11/replay.sh wgm --check|--write. Work only, no timing labels."""

import argparse
from collections import defaultdict
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from codex_review_library import LLVM, read, unbundle
from cpu11.panels import ARCHIVE, BASE, OUT, WORK, footprint
from gfx1201_9.panel import LIB, json_lines
from gfx1201_9.predict import regime
from gfx1201_10.issue_decode import decode
from gfx1201_10.predict import NATIVE
from gfx1201_10.traversal_predict import EDIT, predict
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, parse, publish, require, sha, unique, verified
from graph_origami.panel import local_kernel


def archived(directory, filename):
    return [parse(line) for line in verified(directory / filename, BASE).splitlines()]


def releases(directory, cases):
    """Use the serialized solution index, then the symbol solely to locate already-bound text."""
    tables = parse(verified(directory / 'inventory.json', BASE))['tables']
    groups = defaultdict(list)
    for case in cases:
        groups[case['file']].append(case)
    for name, group in groups.items():
        info = tables[name]
        library = LIB / info['release']
        bundled = library.with_name(library.name.removesuffix('.dat.zlib') + '.co')
        require(sha(library.read_bytes()) == info['release_sha256'] and
                sha(bundled.read_bytes()) == info['co_sha256'], 'changed release')
        records = unique((item['index'], item) for item in read(library)['solutions'])
        with TemporaryDirectory() as temporary:
            bodies = unbundle(bundled, 1201, Path(temporary))
            image = Path(temporary) / 'bundle.hsaco'
            listing = subprocess.check_output([LLVM / 'llvm-readelf', '-W', '--dyn-syms', image], text=True)
            addresses = unique((fields[-1], int(fields[1], 16)) for line in listing.splitlines()
                               if ' FUNC ' in line for fields in [line.split()])
            for case in group:
                record = records[case['solution_index']]
                symbol = record['kernelName']
                body = bodies[symbol]
                require(sha(body) == case['body'] and sha(body.rstrip(b'\0')) == case['code']
                        and sha(symbol.encode()) == case['symbol'], 'changed kernel body')
                yield case, record, decode(image, addresses[symbol], body)


def endpoint(case, kernel, cell, side, slots, expected):
    import _wgm_issue

    api = backend.binding(NATIVE)
    spec = backend.arguments(kernel, cell)
    args = backend.native(spec, revision=NATIVE)
    stock, total, steps, waves, simds, valu, batches = _wgm_issue.estimate(*args, slots)
    require(stock == expected['cycles']['stock'] and steps == (case['grid'] + 63) // 64 and
            waves * 32 == case['threads'] and simds == 2 and valu == 1 and batches == (waves + 1) // 2,
            'changed issue geometry')
    cost = total - stock
    count = slots if side == 'on' else 0
    require(cost == steps * batches * count, 'issue counterfactual failed')
    if 'issue' in expected:
        require(expected['cycles']['issue'] == total and expected['issue']['additive'] == cost,
                'does not reproduce the issue freeze')
    launch, flags = extensions.resolved_launch(cell, kernel)
    require(not flags and launch['warm'] and launch['parts'] == 1 and not launch['lda'] and not launch['ldb']
            and not kernel['swizzleA'] and not kernel['swizzleB'] and spec['tensile']['buffer_load'],
            'expected warm, single-part dense loads')
    result = api.estimate_with_mechanisms(*args, extensions.options(api, launch, 'traffic'))
    trace = extensions.observations(result, cell, 'traffic', launch)
    work = footprint(case, cell['WGM'], trace['resident_workers'])
    require(sum(work['requested']) == trace['l2_read_bytes'] and
            all(value == trace[name] for name, value in expected['traffic'].items()), 'traffic mismatch')
    return dict(step_count=steps, live=trace['resident_workers'], extra_cycles=int(cost), **work)


def trace(directory, graph):
    cases = archived(directory, 'panel.jsonl')
    frozen = unique((row['id'], row) for row in archived(directory, 'predictions.jsonl'))
    proofs = (unique((row['id'], row) for row in archived(directory, 'paths.jsonl'))
              if directory.name == 'single' else {})
    records = {}
    for case, record, window in releases(directory, cases):
        key = case['id']
        price = frozen[key]
        replay = predict(case, record, graph)
        require(price['uid'] == case['uid'] and all(price[name] == replay[name] for name in
                ('recipe_sha256', 'dispatch_sha256', 'graph_trace')), 'different launch or traversal')
        if proofs:
            require(proofs[key] == dict(id=key, uid=case['uid'], code=case['code'], **window)
                    and price['window'] == window['window'], 'wrong branch proof')
        kernel = local_kernel(record)
        before, after, _, _ = backend.close(kernel, regime(case), '', EDIT, graph, revision=NATIVE)
        arms = {}
        for index, (side, cell) in enumerate((('on', before), ('wgm1', after))):
            expected = price['ends'][side]
            candidate = replay['ends'][side]
            require(all(expected[name] == value for name, value in candidate.items() if name != 'cycles') and
                    all(expected['cycles'][name] == value for name, value in candidate['cycles'].items()),
                    'changed native endpoint')
            work = endpoint(case, kernel, cell, side, window['valu_slots'], expected)
            require(work.pop('dispatch') == price['dispatch_sha256'][index], 'tile order differs')
            arms[side] = work
        require(all(arms['on'][name] == arms['wgm1'][name] for name in ('step_count', 'live', 'requested')),
                'traversal changed total work')
        records[key] = dict(id=key, uid=case['uid'], code=case['code'], window=window['window'],
                            valu_slots=window['valu_slots'], scalar=window['scalar'], live=arms['on']['live'],
                            steps=arms['on']['step_count'], requested=arms['on']['requested'],
                            distinct={side: arm['distinct'] for side, arm in arms.items()},
                            issue_cycles=arms['wgm1']['extra_cycles'] - arms['on']['extra_cycles'])
    require(len(records) == len(cases) == len(frozen), 'incomplete trace')
    return [records[case['id']] for case in cases]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--write', action='store_true')
    args = parser.parse_args()
    device = Path('/dev/dxg')
    require(not device.exists() or device.samefile('/dev/null'), 'use replay.sh with the device hidden')
    backend.binding(NATIVE)
    import _wgm_issue

    probe = parse(verified(ARCHIVE / 'single/probe.json', BASE))
    require(sha(Path(_wgm_issue.__file__).read_bytes()) == probe['native_module'], 'different issue observer')
    graph = parse(verified(GRAPH, BASE))
    rows = trace(ARCHIVE / 'wgm', graph) + trace(ARCHIVE / 'single', graph)
    require(len(rows) == len({row['code'] for row in rows}) == 360, 'body collision or omission')
    if args.write:
        OUT.mkdir(exist_ok=True)
    publish(WORK, json_lines(rows), args.write)


if __name__ == '__main__':
    main()
