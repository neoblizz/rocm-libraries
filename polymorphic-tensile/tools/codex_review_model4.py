#!/usr/bin/env python3
"""Usage: codex_review_model4.py MECH_REV — replay frozen work, service and fallback without peer code."""

import argparse
from collections import Counter
import json
from math import comb, gcd
from statistics import median

from codex_review_id4 import DIRECTORY, ESTIMATOR, FREEZE, near, review
from codex_review_pub4 import published
from codex_review_queue import ceildiv, require
from codex_review_schedule4 import accounting, gate


PRIOR = dict(rdna_private=.5, cdna_private=.5, setup_us=0., peer_us=.1263920858125, dispatch_us=4.882718669)


def split(shape, residency, parts, coalesced=False, wgm=8, starts=1, shift=0):
    rows, cols, depth, height, width, step = shape
    require(0 < parts <= ceildiv(depth, step) and residency >= 1 and wgm > 0 and starts > 0, 'unsupported split')
    require(not coalesced or not ceildiv(depth, step) % parts, 'uneven chunk')
    panels = ceildiv(rows, height)
    groups = panels * ceildiv(cols, width)
    capacity = 32 if residency == 1 else 64
    gap = max(0, capacity - groups * parts) / (groups * parts)
    spacing = step * (ceildiv(depth, step) // parts if coalesced else 1)
    addresses = (row * height * depth + step * (row % starts) * 2**shift + part * spacing
                 for part in range(parts) for row in range(panels))
    banks = Counter(address // 128 % 16 for address in addresses)
    chance = sum(comb(count, 2) for count in banks.values()) / max(1, comb(panels * parts, 2))
    period = 2048 // gcd(2048, step if coalesced else parts * step)
    replay = max(0, wgm - period) / wgm if parts > 1 and groups >= capacity else 0.
    left = rows * depth * 2
    cold = min(1., left / 2**26)
    main = left * (1 + cold * chance / 2 + replay) + cols * (depth + rows) * 2
    post = 0 if parts == 1 else 8 * rows * cols * parts
    return dict(slots=capacity, shortfall=gap, pairs=chance, cold=cold, period=period, replay=replay,
                service=main, post=post, idle=main * gap, serial=main + post)


def split_time(state, fraction):
    return (1 + fraction * state['shortfall']) * state['service'] + state['post']


def stream(shape, sizes, grid, packed_tiles, reduction):
    rows, cols, depth, height, width, step = shape
    tiles, iterations = ceildiv(rows, height) * ceildiv(cols, width), ceildiv(depth, step)
    panel = step * (height * sizes[0] + width * sizes[1])
    require(grid <= 304 and not gate(tiles, iterations, grid, reduction), 'ambiguous or multiwave')
    work = accounting(tiles, iterations, grid, packed_tiles, reduction, panel, 4 * height * width)
    work.update(avg_dp=tiles * iterations / 304, longest_dp=ceildiv(tiles, 304) * iterations,
                avg_sk=(tiles * iterations * panel + work['fix_bytes']) / (304 * panel))
    return work


def exposed(work, fraction, mode):
    key = 'longest_dp' if mode == 'dp' else 'longest'
    return fraction * work[key] + (1 - fraction) * work['avg_' + mode]


def anchor(shape, sizes, peak, work, services):
    rows, cols, depth, height, width, step = shape
    left, right, out = sizes
    padded = ceildiv(rows, height) * ceildiv(cols, width) * ceildiv(depth, step)
    near(work['avg_dp'], padded / 304, 'padding')
    issue = 2 * height * width * step * padded / (peak * 1e6)
    cache = (height * left + width * right) * step * padded / 34.4e6
    memory = (rows * cols * out + depth * (rows * left + cols * right)) / 5.3e6
    return services['dispatch_us'] + max(issue, cache, memory) * exposed(
        work, services['cdna_private'], 'dp') / work['avg_dp']


def edited(work, baseline, services):
    dispatch, fraction = services['dispatch_us'], services['cdna_private']
    require(baseline > dispatch, 'nonpositive work')
    rate = (baseline - dispatch) / exposed(work, fraction, 'dp')
    return (rate * exposed(work, fraction, 'sk') + services['setup_us']
            + dispatch * (1 + work['parallel']) + work['rounds'] * services['peer_us'])


def percent(inc, edit):
    return 100 * (edit / inc - 1)


def exposure(estimates):
    trimmed = [median(estimates[:index] + estimates[index + 1:]) for index in range(7)]
    require(0 < min(trimmed) <= median(estimates) <= max(trimmed) < 1, 'outside fitted domain')
    return dict(values=estimates, estimate=median(estimates), leave_block=[min(trimmed), max(trimmed)],
                status='identified')


def evaluate(snapshot, contrasts):
    prior = json.loads(snapshot.text('graph/edits/codex-mech-prior.json'))
    summary = json.loads(snapshot.text('graph/edits/codex-mech-identification.json'))
    record = json.loads(snapshot.text(DIRECTORY + 'id.json'))
    near(prior, dict(model_commit=FREEZE, constants=PRIOR))
    require(summary['estimator_commit'].startswith(ESTIMATOR), 'wrong estimator')
    before, after = [split((1536, 128, 14592, 96, 128, 64), 2, parts) for parts in (1, 2)]
    sizes = (1, 2, 1)
    shapes = dict(W=(16, 19456, 4352, 16, 64, 16), S=(16, 9728, 4352, 16, 64, 16))
    workloads = {key: stream(shape, sizes, 304, shape[1] // 64, 'tree') for key, shape in shapes.items()}
    expected = {'R': dict(base=before, edit_terms=after,
                          pred_pct=percent(split_time(before, .5), split_time(after, .5)))}
    for key, work in workloads.items():
        base = anchor(shapes[key], sizes, 1307.4, work, PRIOR)
        expected[key] = dict(work=work, structural_anchor_us=base, pred_pct=percent(base, edited(work, base, PRIOR)))
    for key, item in zip('RWS', prior['predictions'], strict=True):
        near(item, expected[key] | dict(cell=key, measured_pct=None))
    require(all(item['null_ok'] for item in contrasts.values()) and
            contrasts['R']['delta_pct'] < -contrasts['R']['null_pct'], 'null admission')
    local, whole, skinny = [contrasts[key]['blocks'] for key in 'RWS']
    rdna = exposure([(inc * after['serial'] - edit * before['serial']) /
                     (edit * before['idle'] - inc * after['idle']) for inc, edit in local])
    dispatch = PRIOR['dispatch_us']
    cdna = exposure([1 - 2 * (full - sparse) / (full - dispatch)
                     for (full, _), (sparse, _) in zip(whole, skinny, strict=True)])
    setup = median(edit - inc for inc, edit in whole)
    require(setup > contrasts['W']['null_us'], 'setup indistinguishable from null')
    params = dict(PRIOR, rdna_private=rdna['estimate'], cdna_private=cdna['estimate'], setup_us=setup)
    peer = median(edit - edited(workloads['S'], inc, dict(params, peer_us=0)) for inc, edit in skinny)
    require(peer < 0, 'expected negative diagnostic')
    near(record, dict(parameters=params, identification=dict(rdna_private=rdna, cdna_private=cdna,
         setup_us=dict(estimate=setup, identified=True), peer_us=dict(estimate=peer, identified=False))))
    near(summary, dict(identified=params))
    for key, item in zip('RWS', summary['predictions'], strict=True):
        if key == 'R':
            fitted = percent(split_time(before, params['rdna_private']), split_time(after, params['rdna_private']))
        else:
            base = contrasts[key]['base_edit_us'][0]
            fitted = percent(base, edited(workloads[key], base, params))
            near(item, dict(prior_at_observed_anchor_pct=percent(base, edited(workloads[key], base, PRIOR))))
        near(item, expected[key] | dict(cell=key, measured_pct=contrasts[key]['delta_pct'],
             noise_pct=contrasts[key]['null_pct'], sd_pct=contrasts[key]['sd_pct'], in_sample_pct=fitted))
        print(key, 'prior %+.5f fit %+.5f' % (expected[key]['pred_pct'], fitted))
    print('exposures %.6f %.6f setup %.6f peer estimate %.6f retained %.6f us' %
          (rdna['estimate'], cdna['estimate'], setup, peer, params['peer_us']))
    return params


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    target = published('codex-mech', parser.parse_args().revision)
    evaluate(target, review(target))
