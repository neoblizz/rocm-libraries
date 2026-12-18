#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.plan27 [--draft | --write]. Replay the exposed K10 bill."""

import argparse
from collections import Counter
from math import isclose
import os

from attr11 import budget27, common, released, run27
from attr11.suite27 import ADMISSION, DATA, FROZEN, OUT, PANELS, PASSES, PROGRAM, PROJECTION, REVEAL, subset
from graph_origami import backend, extensions, gsu
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified
from perfwave9 import trace
from perfwave9.panel import compact
from sk11 import packets, price, project


CONTRACT = '8ea83c10cbbe6b4943015a75c3c8351e5ffcaa95'
PREFIX = 'graph/eval11/l15-'


def dependencies(first):
    built = unique((name, digest) for digest, name in
                   (line.split() for line in (PROGRAM / 'build.log').read_text().splitlines()))
    require(all(built[key] == digest for key, digest in first['binaries'].items()
                if key.startswith('/') or key in ('control', 'instrument')), 'T1 stack or control drift')
    require(built['double/probe.cpp'] == sha((PROGRAM / 'double/probe.cpp').read_bytes()), 'probe drift')
    peers = {}
    for path in sorted((PROGRAM / 'peer').glob('*/*')):
        if path.suffix not in ('.py', '.patch'):
            continue
        key = str(path.relative_to(PROGRAM / 'peer'))
        revision = {'sk11': PROJECTION, 'add11': common.ADD}[path.parent.name]
        source = released.read_at(revision, 'tools/' + key)
        require(source == path.read_bytes(), 'peer code drift')
        peers[key] = sha(source)
    require(len(peers) == 14 and first['metrics'] == common.METRICS and run27.staged().items() >=
            dict(first['staged'], **{'tools/attr11/run.py': parse((common.OUT / 'ledger-read.json').read_bytes())['runner']}).items(),
            'T1 instrumentation changed')
    return built, peers


def sources():
    git('merge-base', '--is-ancestor', REVEAL, 'origin/pt/codex-eval11')
    git('merge-base', '--is-ancestor', PROJECTION, 'origin/pt/codex-sk11')
    forecast = project.forecast(ADMISSION)
    raw = compact(forecast)
    edit = project.edit(forecast)
    require(raw == released.read_at(PROJECTION, 'graph/sk11/held-l15.json') and
            compact(edit) == released.read_at(PROJECTION, 'graph/edits/codex-sk11-l15.json'), 'K10 projection drift')
    names = [*project.FILES, 'release', 'commitment', 'reveal', 'score']
    blobs = {key: released.read_at(REVEAL, PREFIX + key + '.json') for key in names}
    hashes = {key + '.json': sha(value) for key, value in blobs.items()}
    document = {key: parse(value) for key, value in blobs.items()}
    require(all(hashes[key + '.json'] == forecast[key + '_sha256'] for key in project.FILES), 'gate or input drift')
    receipt, commit, reveal = (document[key] for key in ('release', 'commitment', 'reveal'))
    prior = reveal['commitment']['revision']
    witness = receipt['peers']['codex-sk11']
    disclosed = reveal['all_registered']['L15']['codex-sk11']
    git('merge-base', '--is-ancestor', PROJECTION, disclosed['verified_tip'])
    git('merge-base', '--is-ancestor', prior, REVEAL)
    labels = released.read_at(REVEAL, PREFIX + 'labels.jsonl')
    hashes['labels.jsonl'] = sha(labels)
    require(receipt['panel'] == commit['panel'] == document['score']['panel'] == 'L15' and receipt['decision'] == 'released'
            and witness['revision'] == PROJECTION and witness['sha256'] == sha(raw) == commit['forecast_sha256']['codex-sk11']
            and disclosed == dict(witness, verified_tip=disclosed['verified_tip'], verified_at=disclosed['verified_at'])
            and released.read_at(prior, PREFIX + 'commitment.json') == blobs['commitment']
            and commit['labels_sha256'] == hashes['labels.jsonl'] and commit['receipt_sha256'] == hashes['release.json']
            and all(receipt[key] == forecast[key] for key in ('plan_sha256', 'packets_sha256', 'methods', 'caveat')),
            'unbound K10 vectors or E107 labels')
    gate = document['gate']['run']
    trace.metadata([gate['before'], gate['after']])
    evidence = dict(reveal=REVEAL, commitment=prior, forecast=PROJECTION, forecast_sha256=sha(raw),
                    price_source=forecast['source'], hashes=hashes)
    return forecast, edit, document, released.keyed(labels, 256), evidence


def endpoint(row, arm, bill, api):
    """Rebuild serialized K4 inputs. Only read stock totals and native intermediates, never select a solution."""
    recipe, launch = row['recipe'], row['arms'][arm]
    size = recipe['size']
    height, width, batch, depth = row['shape']
    tile_m, tile_n, depth_u = row['tile']
    cell = dict(arch='gfx942', M=height, N=width, batch=batch, K=depth, transA=recipe['transA'], transB=recipe['transB'],
                MT0=tile_m, MT1=tile_n, DU=depth_u, dtype='f64', dtypeB='f64', GA=4, GSU=0, GSUC=0, GSUWGMRR=0,
                PGR=size['PrefetchGlobalRead'], SU=0, mapping=0, shift=0, uso=1, ws_bpe=8, occupancy=size['CUOccupancy'],
                TPS='SK', WA='static', sk_grid=launch['grid'], planned_reduction=launch['reduction'], WGM=bill['wgm'])
    resolved, flags = extensions.resolved_launch(cell, recipe)
    resolved['sk_tiles'] = row['tiles']
    spec = backend.arguments(recipe, cell)
    spec['config']['workspace_size'] = launch['budget']
    spec['tensile']['stream_k_per_tile_extra_iters'] = True
    require(flags == ['static_region_model'] and sha(encode(dict(spec=spec, launch=resolved))) == bill['inputs'],
            'changed native inputs')
    inputs = backend.native(spec, revision=gsu.PRODUCT)
    native = api.compute_gemm_intermediates(*inputs)
    context = native.context
    total, tile, post = native.total_latency, native.tile.L_tile_total, native.L_parallel_reduce_residual
    main, *helper = launch['launches']
    parallel = arm == 'S' and row['kind'] == 'parallel'
    require(total == bill['cycles'] == bill['stock_cycles'] and bill['fixup_cycles'] == 0 and
            context.splitting_factor == bill['parts'] and context.num_output_tiles == row['tiles']
            and context.num_wgs == main['groups'] == bill['grid'] and context.num_timesteps == 1
            and context.reduction_strategy == (api.reduction_t.Parallel if parallel else api.reduction_t.Tree)
            and tile == api.compute_tile_latency(*inputs, context) > 0 and 0 <= post < total and (post > 0) == parallel
            and len(helper) == int(parallel) and isclose(tile + 9900 + post, total, rel_tol=1e-12), 'native breakdown')
    return dict(grid=main['groups'], waves=main['groups'] * (main['width'] // 64), tile=tile, post=post,
                total=total, partial_bytes=bill['partial_bytes'], post_grid=helper[0]['groups'] if parallel else 0,
                proxy_grid=-(-(height * width) // 256) if parallel else 0)


def census(built, forecast, document, labels):
    proof, rows, bills = project.source()
    jobs, gate = document['jobs'], document['gate']
    build, selected, tasks = jobs['build'], {}, {}
    require(proof == forecast['source'] and proof['product'] == gsu.PRODUCT and build['probe_inputs']
            and build['hip'] == built['/opt/rocm/lib/libamdhip64.so'] and build['probe_source'] ==
            (PROGRAM / 'double/original.sha256').read_text().strip(), 'wrong probe or native revision')
    build.update(probe=built['double/probe'], probe_source=built['double/probe.cpp'])
    require(labels.keys() == document['release']['rows'].keys() == forecast['rows'].keys() == jobs['jobs'].keys()
            and len(set(label['body'] for label in labels.values())) == 256, 'case mismatch')
    api = backend.binding(gsu.PRODUCT)
    for case, label in labels.items():
        row, bill = rows[case], bills[case]
        peer, job = forecast['rows'][case], jobs['jobs'][case]
        require(price.pair(row) == bill and peer['bill_sha256'] == sha(compact(bill)) and not any(bill['hints'])
                and peer['packets_sha256'] == sha(compact(row['arms'])) == job['packets_sha256']
                and all(row[key] == job[key] == peer[key] for key in (*packets.KEYS, 'kind'))
                and all(row[key] == label[key] for key in ('body', 'uid', 'symbol', 'problem', 'kind'))
                and label['observed'] == label['first']['observed'] and label['pair'] == 'ST' and label['gsu'] == [0, 0]
                and label['natural'] == row['parts'] and label['parts'] == 1 and label['ga'] == 4
                and label['launches'] == [len(row['arms'][arm]['launches']) for arm in 'ST']
                and label['workspace_bytes'] == [row['arms'][arm]['workspace'] for arm in 'ST'], 'wrong incumbent')
        ends = {arm: endpoint(row, arm, bill['endpoints'][arm], api) for arm in 'ST'}
        delta = document['release']['rows'][case]
        require(delta == dict(F0=bill['F0']['delta_pct'], zero=0.) and
                all(peer['cycles'][arm] == [ends[arm]['total']] for arm in 'ST'), 'wrong delta')
        padded = 2 * row['tiles'] * row['tile'][0] * row['tile'][1] * row['iters'] * row['tile'][2]
        selected[case] = dict(case=case, ga=4, kind=row['kind'], dtype='f64/f64/f64', natural=row['parts'], parts=1,
                              padded=padded, arms=ends, packets_sha256=job['packets_sha256'], delta_pct=delta)
        tasks[case] = dict(job, weight=1, gates=gate['rows'][case]['gates'])
    return build, selected, tasks


def freeze(args):
    require(os.environ['HIP_VISIBLE_DEVICES'] == '-1' and os.path.samefile('/dev/null', '/dev/dxg'), 'use cpu.sh')
    first = parse(verified(released.FORECAST, released.PIN))
    built, peers = dependencies(first)
    forecast, edit, document, labels, proof = sources()
    build, selected, tasks = census(built, forecast, document, labels)
    files, tables = {}, {}
    for group, (kind, count) in PANELS.items():
        prices = {case: item for case, item in selected.items() if item['kind'] == kind}
        require(len(prices) == count, 'wrong reduction population')
        jobs = dict(panel=group, build=build, abi='double', order=common.order(prices),
                    jobs={case: tasks[case] for case in prices})
        subset(jobs, f'{group}-C-0000-{count:04}')
        vector, manifest = b''.join(map(compact, prices.values())), compact(jobs)
        path = OUT / (group.lower() + '-predicted.jsonl')
        files[path], files[DATA / f'{group}-jobs.json'] = vector, manifest
        tables[group] = dict(kind=kind, bodies=count, passes=PASSES, path=str(path.relative_to(ROOT)),
                             sha256=sha(vector), jobs_sha256=sha(manifest))
        print(group, count, 'resolved', sum(labels[case]['resolved'] for case in prices),
              'helper', Counter(bool(item['arms']['S']['post']) for item in prices.values()), sha(vector)[:12])
    record = {key: edit[key] for key in ('ops', 'nodes', 'edges', 'regime', 'invariant', 'caveat')}
    staged = run27.staged()
    staged.pop(budget27.CHECK)
    staged[budget27.RUNNER] = sha(released.read_at(budget27.FORECAST_PIN, budget27.RUNNER))
    record.update(schema='attr11/t27/forecast/1', status='exposed analysis only', path=forecast['graph_paths']['gsu_strict'],
                  structural_changes=[], deployment=False, measured_delta=None, predicted_delta=tables, evidence=proof,
                  binaries=built, peers=peers, staged=staged, metrics=first['metrics'], definitions=first['definitions'],
                  units='F0 percent 100*(T/S-1), tile/post/total native cycles, partial_bytes both ways, padded FLOPs',
                  contract=dict(revision=CONTRACT, section='notes/codex-attr11.md:T27', seed=11114, draws=10000,
                                priority=list(PANELS), max_seconds=300, cumulative_seconds=600, cuts=first['contract']['cuts'],
                                bodies=256, jobs=768, primary='parallel: mean main gap and main minus post gap negative',
                                secondary='negative tree main gap, lower work but worse service, negative EA change, '
                                          'positive EA vs residual rank; positive parallel T mean tile/work gap',
                                support='report T only separately from pairs, no GHz from M/U; C before R and W',
                                post='S parallel only; native proxy VW1, 4 B partial reads; sign open'))
    run27.validate(record)
    if args.draft:
        return
    if args.write:
        OUT.mkdir(parents=True, exist_ok=True)
    for path, raw in files.items():
        if path.parent == DATA:
            if args.write and not path.exists():
                with path.open('xb') as stream:
                    stream.write(raw)
            require(path.read_bytes() == raw, 'job drift')
        else:
            publish(path, raw, args.write and not path.exists())
    require(encode(record) == verified(FROZEN, budget27.FORECAST_PIN), 'T27 freeze replay drift')
    print('verified forecast', sha(encode(record)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--draft', action='store_true')
    mode.add_argument('--write', action='store_true')
    freeze(parser.parse_args())
