#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval10.confirmation [--write]  # S13 CPU registration"""

import argparse
from collections import Counter, defaultdict
import random

from detaxis.registry import expand
from eval10 import panel, strata
from graph_origami.backend import cache_hint
from graph_origami.evidence import ROOT, encode, require, sha
from perfwave9 import inline
from perfwave9.inventory import RELEASES, load, tables
from perfwave9.panel import IDENTITY, candidates, compact, save, supported
from perfwave9.panel_c import LIMITS, QUOTA
from perfwave9.panel_d import continue_draw, crosswalk, token
from perfwave9.panel_e import exact_cell
from steer8.regime import ceil_div


REGISTRATION = panel.OUT / 'g-plan.json'
SEED = 9421018
PRIMARY = ('GA3/g1', 'GA3/g2', 'GA3/g4', 'GA3/g8')
FORCED = ('GA3/forced4', 'GA3/forced8')


def history():
    previous, kernels, blocked, proof, releases = strata.history()
    prior = panel.plan('F')
    require(proof == prior['history'] and releases == prior['releases'], 'history before F changed')
    for row in prior['rows']:
        for field in (*IDENTITY, 'macro'):
            blocked[field].add(token(row, field))
    expand(list(kernels.values()), blocked)
    proof['sha256'][str(strata.REGISTRATION.relative_to(ROOT))] = panel.F_PLAN
    proof['including_f'] = {key: len(values) for key, values in blocked.items()}
    proof['including_f_sha256'] = sha(encode({key: sorted(values) for key, values in blocked.items()}))
    previous.extend(prior['rows'])
    require(all(token(row, field) in blocked[field] for row in previous for field in IDENTITY), 'exclusion gap')
    return previous, kernels, blocked, proof, releases


def category(row):
    if row['natural'] == 1 and row['parts'] in (4, 8):
        return 'GA3/forced' + str(row['parts'])
    return exact_cell(row)


def intervention(row, size, parts):
    cell = row['cell']
    if inline.refusal(row, parts) or inline.workspace_refused(row, parts):
        return False
    if 4 * row['tiles'] * cell['MT0'] * cell['MT1'] * parts > strata.PREFERENCE:
        return False
    capacity = 304 * size['CUOccupancy']
    return ceil_div(row['tiles'] * parts, capacity) > ceil_div(row['tiles'], capacity)


def pools(blocked, releases):
    rng = random.Random(SEED)
    representatives = defaultdict(dict)
    screen = Counter()
    scarce = []
    for job in tables(RELEASES):
        header, items, choices = load(job)
        require(header == releases[job[0]]['tables'][job[2]], 'changed release')
        eligible = {index: item for index, item in items.items() if not supported(item, blocked)
                    and item['recipe']['size']['globalAccumulation'] == 3}
        for choice in choices:
            if choice[1] not in eligible:
                continue
            for row in candidates(eligible, [choice], blocked, rng, **LIMITS):
                screen[exact_cell(row)] += 1
                if exact_cell(row) not in PRIMARY:
                    continue
                kernel = eligible[row['index']]
                size = kernel['recipe']['size']
                instruction = [16, 16, 8 if kernel['dtype'] == 'f32' else 16, 1]
                if (kernel['threads'] not in (128, 256) or size['matrixInstruction'] != instruction
                        or any(cache_hint(size, operand) for operand in ('A', 'B'))):
                    screen['outside_model'] += 1
                    continue
                row.update(stratum='primary', id='pw10-' + sha(compact([SEED, row['uid'], row['problem']]))[:16])
                if row['natural'] == 8:
                    scarce.append(row)
                    continue
                variants = [row]
                if row['natural'] == 1:
                    for parts in (4, 8):
                        if intervention(row, size, parts):
                            variants.append(dict(row, parts=parts, stratum=f'forced{parts}'))
                            screen[f'eligible_forced{parts}'] += 1
                key = row['uid'], row['size_class'], row['starts'] > 1
                for variant in variants:
                    options = representatives[category(variant)]
                    if key not in options or variant['id'] < options[key]['id']:
                        options[key] = variant
    return scarce, {group: list(options.values()) for group, options in representatives.items()}, screen


def draw():
    previous, kernels, blocked, proof, releases = history()
    scarce, options, screen = pools(blocked, releases)
    available = {key: values.copy() for key, values in blocked.items()}
    picks = strata.match(scarce)[:QUOTA]
    supply = {'GA3/g8': dict(eligible_rows=len(scarce), eligible_bodies=len({row['body'] for row in scarce}),
                             selected=len(picks), novel=sum(row['novel_macro'] for row in picks))}
    for group in (PRIMARY[:-1], FORCED):
        for row in picks:
            for field in IDENTITY:
                available[field].add(token(row, field))
        chosen, detail = continue_draw({cell: options[cell] for cell in group}, available, previous, classify=category)
        picks.extend(chosen)
        supply.update(detail)
    rows = [row for cell in PRIMARY + FORCED for row in picks if category(row) == cell]
    chosen, schedules = crosswalk(rows, kernels, blocked, previous, 3)
    require(len(rows) == len(picks) and all(row['ga'] == 3 and row['cell']['batch'] == 1
            and not inline.refusal(row, max(row['natural'], row['parts'])) for row in rows), 'wrong GA3 support')
    frame = dict(schema='eval10/ga3-confirmation/1', cohort='G', seed=SEED, history=proof, releases=releases,
                 limits=dict(**LIMITS, forced_logical=strata.SPACE, forced_padded=strata.PREFERENCE),
                 eligibility='C shape screen on exact keys through F. Zero A/B hints and supported matrix work. '
                             'Match g8 by body and problem first. Other cells use minimum hash per UID, size class, '
                             'multi-start flag and intervention; E priority with earlier counts. Primary before forced. '
                             'Forced cells require extra resident cohorts. No repeated identity, replacement or pooling.',
                 primary=dict(cells=list(PRIMARY), method='Fp', comparator='F0', seed=10032, draws=10000),
                 secondary=list(FORCED), quota=QUOTA, schedules=schedules, screen=screen, supply=supply,
                 embargo='No timing until independent forecast verified and release published.', rows=rows, kernels=chosen)
    inline.validate_limits(frame)
    return frame


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    frame = draw()
    raw = compact(frame)
    save(REGISTRATION, raw, args.write)
    print(sha(raw), len(raw), frame['history']['including_f'])
    print(frame['screen'], frame['schedules'], frame['supply'])
