#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.local_release [--issue ADD_GF]  # E27, device hidden."""

import argparse
from datetime import datetime, timedelta
from pathlib import Path
import subprocess

from eval10.timed import REGISTRY, blob
from eval11 import g1, gf, local_run, release
from gfx1201_axis.worker import LOCK, PTQ
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save


GROUP = 'GF'
FILE = gf.path('release.json')
EDIT = release.edit_file(GROUP)


def admission(config, pin):
    raw = verified(gf.path('gate.json'), pin)
    gate = parse(raw)
    local_run.verify('gate', gate, config)
    cut = parse(verified(gf.path('interruption.json'), pin))
    require(cut['commit'] == gate['start']['commit'] and not cut['timed_calls']
            and cut['jobs_sha256'] == sha(compact(config)) and cut['sealed'] == 216
            and len(cut['unsealed']) == 12, 'GF interrupted prefix')
    for index, old in enumerate(cut['unsealed'], start=cut['sealed']):
        current = gate['records'][index]
        require(dict(old, start_ns=current['start_ns'], end_ns=current['end_ns']) == current,
                'changed untimed fingerprints after restart')
    return sha(raw), gate['start']['commit']


def verify_bills(frame, bound, document, components):
    require(sha(components) == document['components_sha256'], 'changed GF components')
    for row, bill in zip(frame['rows'], map(parse, components.splitlines()), strict=True):
        case = row['id']
        item = document['rows'][case]
        require(case == bill['case'] and set(bill['arms']) == set(item['packet_sha256']) == set(item['ops']) == set('ST')
                and all(row[key] == item[key] for key in ('index', 'code', 'tiles', 'dtype', 'out', 'batch'))
                and item['delta_cycles'] == item['cycles']['T'][0] - item['cycles']['S'][0], 'wrong GF bill identity')
        for arm, packet in bound[case].items():
            entry = bill['arms'][arm]
            parts = packet['gsu']
            require(entry['cycles'] == item['cycles'][arm][0] and item['ops'][arm] == packet['ops']
                    and entry['packet_sha256'] == item['packet_sha256'][arm] == [op['sha'] for op in packet['launches']]
                    and entry['gsu'] == parts and entry['grid'] == row['tiles'] * parts
                    and entry['partial_bytes'] == (8 * row['M'] * row['N'] * parts if parts > 1 else 0)
                    and (parts > 1 or entry['cycles'] == entry['raw_stock_cycles']), 'unbound GF endpoint')


def contract(registration, peers, pin):
    frame, plan_sha, text = gf.plan(registration['revision'])
    raw = verified(gf.path('jobs.json'), pin)
    config = parse(raw)
    require(raw == compact(gf.jobs(registration['revision'])), 'GF command changed')
    gate_sha, binding = admission(config, pin)
    sources = {name: sha(verified(gf.path(name), pin)) for name in (*gf.NAMES, 'jobs.json')}
    peer = peers[release.ADD]
    document = release.frozen(release.ADD, GROUP, peer)
    registered = release.chronology(registration)
    pushed = release.chronology(peer)[1]
    deadline = datetime.fromisoformat(document['deadline'])
    require(registration['branch'] == gf.PUBLISHER and registration['revision'] == document['plan']
            and registered[1] <= pushed <= deadline == registered[0] + timedelta(minutes=45)
            and document['peer'] == binding and document['wire'] == g1.WIRE and document['hashes'] == sources
            and document['primary'] == gf.PRIMARY and document['scope'] == 'all'
            and registration['bound_arms_sha256'] == config['bound_map_sha256'] == document['bound_map_sha256'],
            'wrong GF forecast registration or deadline')
    scans = parse(verified(gf.path('disjoint.json'), pin))
    screen = parse(verified(gf.path('screen.json'), pin))
    require(document['exclusion'] == dict(counts=scans['closure']['counts'], hits=scans['hits'], pilot=g1.PILOT,
                                         history_sha256=scans['history_sha256'], directions=screen['directions']),
            'changed GF exclusion boundary')
    prices = release.project(frame, plan_sha, sha(text.encode()), {release.ADD: document}, config['bound_map_sha256'])
    bound = g1.api().bind(frame, text)
    verify_bills(frame, bound, document, blob(peer['revision'], g1.PREFIX + 'gf-components.jsonl'))
    graph = parse(blob(peer['revision'], 'polymorphic-tensile/graph/edits/codex-add11-gf-forecast.json'))
    require(graph['predicted_delta']['sha256'] == peer['sha256'] and graph['primary'] == gf.PRIMARY and
            graph['path'] == document['graph_paths']['F0'] and graph['measured_delta'] is None, 'wrong GF graph')
    staged = {file.relative_to(ROOT).as_posix(): sha(blob(pin, file.relative_to(ROOT.parent))) for file in files()}
    return dict(schema='eval11/gf-release/1', panel=GROUP, registration=registration, peers=peers, hashes=sources,
                plan_sha256=plan_sha, packets_sha256=sources['packets.tsv'], gate_sha256=gate_sha, staged=staged,
                primary=frame['primary'], secondary=frame['secondary'], replicate=frame['replicate'],
                methods=document['methods'], rows=prices, path=graph['path'], components_sha256=document['components_sha256'])


def edit(record, measured=None):
    result = release.edit(record, measured)
    result.update(architecture='gfx1201', regime='GF: automatic GA2, USO1 on S and T, batch 1, F16/BF16, '
                  '32 host units, 64 analytical CUs. U is a bit-identical clone of S, not a forecast arm.')
    result['predicted_delta'].update(path=record['path'], backend='Native Origami at the serialized GSU; zero is the null.')
    result['evidence'].append('graph/eval11/gf-interruption.json')
    return result


def files():
    return [PTQ, LOCK, Path(__file__), Path(local_run.__file__), Path(g1.__file__), Path(gf.__file__), Path(release.__file__)]


def issue(revision):
    require(not gf.path('commitment.json').exists() and not EDIT.exists() and not FILE.exists(), 'GF already issued')
    for file in files():
        verified(file, 'HEAD')
    config = parse(verified(gf.path('jobs.json'), 'HEAD'))
    registration = release.push(gf.PUBLISHER, config['registration'])
    registration['bound_arms_sha256'] = config['bound_map_sha256']
    peers = {release.ADD: release.observe(release.ADD, GROUP, revision)}
    receipt = contract(registration, peers, 'HEAD')
    save(FILE, compact(receipt), True)
    save(EDIT, compact(edit(receipt)), True)
    subprocess.run([PTQ, 'freeze', FILE], check=True)
    return receipt


def check(pin=None):
    if pin is None:
        subprocess.run([PTQ, 'check-frozen', FILE], check=True, stdout=subprocess.DEVNULL)
        for file in files():
            verified(file, 'HEAD')
    pin = pin or git('rev-parse', 'HEAD')
    raw = verified(FILE, pin)
    receipt = parse(raw)
    require(parse(blob(pin, REGISTRY))[FILE.relative_to(ROOT.parent).as_posix()]['sha256'] == sha(raw)
            and raw == compact(contract(receipt['registration'], receipt['peers'], pin))
            and blob(pin, EDIT.relative_to(ROOT.parent)) == compact(edit(receipt)), 'GF freeze drift')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--issue')
    args = parser.parse_args()
    receipt = issue(args.issue) if args.issue else check()
    print(GROUP, len(receipt['rows']), receipt['methods'], sha(compact(receipt)))
