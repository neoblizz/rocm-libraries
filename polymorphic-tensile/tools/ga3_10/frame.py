#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.frame (P20 exposed packets only)."""

from collections import Counter
from pathlib import Path

from graph_origami.evidence import ROOT, parse, require, sha, unique, verified
from perfwave9 import inline, schedule, trace
from perfwave9.panel import compact
from perfwave9.worker import INLINE_RUN


DATA = Path.home() / 'pt-data/codex-ga3-10'
OUT = ROOT / 'graph/ga3-10'
TOOLS = ROOT / 'tools/ga3_10'
PIN = '380f41c9e8843ab197461f51e067f0c1bfdad9f8'
PARTS = (1, 2, 4, 8)


def exposed():
    frame = inline.population()
    run_raw = verified(inline.RUN, PIN)
    run = parse(run_raw)
    plan = verified(inline.PLAN, PIN)
    prices = verified(inline.PRICES, PIN)
    packed = inline.PACKED.read_bytes()
    require(sha(run_raw) == INLINE_RUN and run['plan_sha256'] == sha(plan) and sha(prices) == run['price_sha256']
            and plan == compact(inline.registration(frame))
            and sha(packed) == run['build']['packets_sha256'] == parse(prices)['packets_sha256'], 'P20 binding')
    images = inline.packets(frame, packed.decode('ascii'))
    selected = {}
    for row in frame['rows']:
        case = row['id']
        kernel = frame['kernels'][row['uid']]
        command = run['jobs'][case]['command']
        name, allowed, pairs = trace.decode(command)
        arms = {key: images[case][key] for key in allowed}
        require(name == case and command == schedule.command(row, arms, pairs), 'not an admitted P20 packet')
        if not set('248') <= arms.keys():
            continue
        sides = [('S' if row['natural'] == 1 else '1'), '2', '4', '8']
        chosen = {side: arms[side] for side in sides}
        for parts, packet in zip(PARTS, chosen.values(), strict=True):
            launch, = packet['launches']
            require(packet['gsu'] == parts == launch['raw'][1] & 0x3fff
                    and launch['groups'] == row['tiles'] * parts and launch['width'] == kernel['threads']
                    and launch['symbol'] == row['symbol'] and packet['mode'] == 1, 'not the strict incumbent')
        job = dict(run['jobs'][case], command=schedule.command(row, chosen, []))
        selected[case] = row, kernel, chosen, job
    counts = Counter(row['natural'] == 1 for row, *_ in selected.values())
    require(counts == {True: 116, False: 412} and len(unique((row['body'], row['uid'])
            for row, *_ in selected.values())) == 528, 'not the common support')
    return selected, run['build']


if __name__ == '__main__':
    rows, build = exposed()
    print(len(rows), Counter(row['natural'] for row, *_ in rows.values()), build['packets_sha256'])
