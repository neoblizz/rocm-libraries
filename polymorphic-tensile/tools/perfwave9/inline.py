#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.inline plan|inputs|packets|jobs|eligible [--write]  # exposed only"""

import argparse
from collections import Counter
import math

from codex_review_library import read
from graph_origami.evidence import parse, require, sha, unique
from perfwave9.inventory import DATA, OUT, RELEASES
from perfwave9.panel import IDENTITY, compact, save
from perfwave9.protocol import BLOCKS, HOT, PANELS, WARM, bind, endpoint, inputs, plan, uid_number
from perfwave9.schedule import command, receipt, tranche
from perfwave9.trace import INLINE_DISCOVERY, decode
from perfwave9.worker import INLINE_BOUND, INLINE_JOBS


PLAN = OUT / 'inline-plan.json'
PACKED = DATA / 'inline-packed.tsv'
PRICES = OUT / 'inline-prices.json'
JOBS = OUT / 'inline-jobs.json'
REFUSAL = OUT / 'inline-refusal.json'
RUN = OUT / 'inline-run.json'
TARGETS = (1, 2, 4, 8)
MIN_K = 32


def population():
    frames = [plan(), plan('C')]
    require(frames[0]['releases'] == frames[1]['releases'], 'changed device releases')
    rows = [dict(row, origin=tranche(row['uid']) if index == 0 else 'C')
            for index, frame in enumerate(frames) for row in frame['rows'] if row['ga'] == 3]
    for field in (*IDENTITY, 'id'):
        require(len({row[field] for row in rows}) == len(rows) == 883, 'not the exposed GA3 panel')
    kernels = {row['uid']: frame['kernels'][row['uid']] for frame in frames for row in frame['rows'] if row['ga'] == 3}
    return dict(rows=rows, kernels=kernels, releases=frames[0]['releases'])


def validate_limits(frame):
    tables = {}
    for row in frame['rows']:
        release = row['release']
        name = frame['kernels'][row['uid']]['table']
        tables.setdefault((release, name), []).append(row)
    for (release, name), rows in sorted(tables.items()):
        path = RELEASES[release] / (name + '.dat.zlib')
        require(sha(path.read_bytes()) == frame['releases'][release]['tables'][name]['table'], 'table changed')
        records = unique((item['index'], item) for item in read(path)['solutions'])
        for row in rows:
            item = records[row['index']]
            limits = [pred['value'] for pred in item['problemPredicate']['value'] if pred['type'] == 'GlobalSplitUCheckMinK']
            require(limits == [[MIN_K, -1]] and item['solutionUid'] == uid_number(row['uid'])
                    and item['sizeMapping']['globalAccumulation'] == 3, 'serialized split limit changed')


def targets(row):
    return [parts for parts in TARGETS if row['natural'] > 1 or parts > 1]


def refusal(row, parts):
    cell = row['cell']
    if parts > 1 and cell['K'] < parts * MIN_K:
        return 'min_k'
    if parts > math.ceil(cell['K'] / cell['DU']):
        return 'origami'
    return None


def arms(row, kernel):
    sides = {'S': endpoint(row, kernel, 'S')}
    for parts in targets(row):
        if not refusal(row, parts):
            sides[str(parts)] = endpoint(dict(row, parts=parts), kernel, 'T')
    return sides


def design(row, kernel):
    sides = arms(row, kernel)
    natural = row['natural']
    requested = targets(row)
    refused = [parts for parts in requested if str(parts) not in sides]
    aliases = [parts for parts in requested if parts == natural]
    transitions = {str(parts): 'S' + str(parts) for parts in requested if parts not in refused + aliases}
    anchored = {str(parts): ('S' if natural == 1 else '1') + str(parts)
                for parts in TARGETS[1:] if parts not in refused + aliases}
    if natural > 1:
        anchored[str(natural)] = 'S1'
    pairs = sorted(set(transitions.values()) | set(anchored.values()))
    require(all(side['mask'] == 3 and side['mode'] == 1 and not side['wgm'] for side in sides.values()),
            'unprotected arm')
    return dict(origin=row['origin'], uid=row['uid'], natural=natural, requested=requested,
                refused_min_k=[part for part in refused if refusal(row, part) == 'min_k'],
                refused_origami=[part for part in refused if refusal(row, part) == 'origami'],
                aliases=aliases, arms={key: item['gsu'] for key, item in sides.items()}, from_natural=transitions,
                from_one=anchored, pairs=pairs)


def registration(frame):
    traces = {}
    for group, filename in (('A', 'dp-A.json'), ('B', 'dp-B.json'), ('C', 'c-C.json')):
        raw = (OUT / filename).read_bytes()
        traces[filename] = sha(raw)
        population_ids = {row['id'] for row in frame['rows'] if row['origin'] == group}
        exposed = parse(raw)['rows']
        require(population_ids and all(not exposed[case]['failed'] and exposed[case]['pairs'] for case in population_ids),
                'unexposed case')
    cases = {row['id']: design(row, frame['kernels'][row['uid']]) for row in frame['rows']}
    return dict(schema='perfwave9/inline/1', population='Exposed GA3 from A, B and C only. Not held out. No fitting.',
                plans={group: PANELS[group] for group in ('AB', 'C')}, exposures=traces, min_k_per_part=MIN_K,
                rule='Strict USO1 both arms. S natural. Numerals force g; identical packets gated but not timed.',
                orientation='from_natural: S to target. from_one: direct 1 to g, except S1 uses the same raw blocks '
                            'with arms exchanged. Never pool those views. Cost positive means slower.',
                protocol='8 alternating ABBA/BAAB, 4 warm + 48 hot, median ratio and maximum median arm mirror.',
                counts={key: sum(len(case[key]) for case in cases.values()) for key in
                        ('requested', 'refused_min_k', 'refused_origami', 'aliases', 'arms', 'from_natural', 'from_one', 'pairs')},
                cases=cases)


def packets(frame, text):
    result = bind(frame, text, resolve=arms)
    original = {}
    for lane in ('', 'c-'):
        original.update(parse((OUT / (lane + 'jobs.json')).read_bytes())['jobs'])
    for row in frame['rows']:
        case = row['id']
        _, prior, _ = decode(original[case]['command'])
        for name, item in result[case].items():
            main, = item['launches']
            require(main['space'] <= 512 << 20 and (main['space'] <= 256 << 20 or name == '8'), 'workspace limit')
            if name == 'S' or item['gsu'] == row['parts']:
                old = prior['S' if name == 'S' else 'T'][2][0].split()
                require(old[4:] == [main['sha'], str(main['groups']), str(main['width'])], 'original packet drift')
            if item['gsu'] == row['natural']:
                require(main == result[case]['S']['launches'][0], 'not an alias of S')
    return result


def jobs(frame, data):
    text = PACKED.read_text()
    bound = packets(frame, text)
    raw = PRICES.read_bytes()
    prices = parse(raw)
    require(prices['plan_sha256'] == sha(PLAN.read_bytes()) and prices['packets_sha256'] == sha(text.encode())
            and prices['rows'].keys() == data['cases'].keys(), 'price roster')
    images = {key: frame['releases'][key]['images'] for key in RELEASES}
    build = receipt('inline-', text, images)
    build['input_sha256'] = sha(('\n'.join(inputs(frame, resolve=arms)) + '\n').encode())
    rows = {}
    for row in frame['rows']:
        case = row['id']
        pairs = data['cases'][case]['pairs']
        require(set(pairs) == prices['rows'][case]['delta_pct'].keys(), 'unpriced pair')
        rows[case] = dict(tranche='I', release=row['release'], command=command(row, bound[case], pairs),
                          weight=math.prod(row['cell'][field] for field in 'MNK') * len(pairs))
    return dict(schema='perfwave9/jobs/1', build=build, plan_sha256=sha(PLAN.read_bytes()), price_sha256=sha(raw),
                blocks=BLOCKS, hot=HOT, warm=WARM, jobs=rows)


def workspace_refused(row, parts):
    cell = row['cell']
    return parts > 1 and cell['M'] * cell['N'] * 4 * parts > 128 << 20


def eligible(frame, data):
    original, first = JOBS.read_bytes(), REFUSAL.read_bytes()
    audit, result = parse(first), parse(original)
    require(sha(original) == audit['jobs_sha256'] == INLINE_JOBS and sha(compact(data)) == INLINE_BOUND
            and audit['start']['commit'] == INLINE_DISCOVERY and audit['start']['mode'] == 'gate'
            and result['jobs'].keys() == data['cases'].keys() == audit['rows'].keys(), 'wrong discovery')
    exclusions = {}
    for row in frame['rows']:
        case = row['id']
        job, prior = result['jobs'][case], audit['rows'][case]
        identity, bindings, pairs = decode(job['command'])
        parts = data['cases'][case]['arms']
        require(identity == case and parts.keys() == bindings.keys() and not prior['pairs'], 'arm drift')
        refused = [arm for arm in bindings if workspace_refused(row, parts[arm])]
        require(prior['failed'] == refused[:1] and 'S' not in refused, 'unexpected first refusal')
        if not refused:
            require(bindings.keys() == prior['gates'].keys(), 'incomplete discovery gate')
            continue
        require(prior.get('status') == 3 and not prior['gates'], 'not a pre-gate workspace refusal')
        exclusions[case] = refused
        header = job['command'].split()[:8]
        commands = job['command'].split()[8:-len(pairs)]
        require(len(commands) == 13 * len(bindings), 'not main-only')
        retained = []
        for index, arm in enumerate(bindings):
            fields = commands[13 * index:13 * (index + 1)]
            require(fields[0] == arm and fields[-1] == '0', 'unexpected command')
            if arm not in refused:
                retained.extend(fields)
        legal = [pair for pair in pairs if set(refused).isdisjoint(pair)]
        require(legal and job['weight'] % len(pairs) == 0, 'no legal contrasts')
        header[-1] = str(len(bindings) - len(refused))
        job.update(command=' '.join(header + retained + legal), weight=job['weight'] // len(pairs) * len(legal))
        require(decode(job['command']) == (case, {arm: value for arm, value in bindings.items() if arm not in refused},
                                           legal), 'changed permitted arm')
    return dict(result, original_sha256=INLINE_JOBS, discovery_sha256=sha(first), workspace_refusals=exclusions,
                predicate='WorkspaceCheck: exclude g > 1 with 4*M*N*g > 128 MiB, not the padded allocation.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('plan', 'inputs', 'packets', 'jobs', 'eligible'))
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    frame = population()
    data = registration(frame)
    if args.action == 'plan':
        validate_limits(frame)
    save(PLAN, compact(data), args.write and args.action == 'plan')
    if args.action == 'plan':
        print(sha(compact(data)), data['counts'], Counter(row['origin'] for row in frame['rows']))
    elif args.action == 'inputs':
        print(*inputs(frame, resolve=arms), sep='\n')
    elif args.action == 'packets':
        result = packets(frame, PACKED.read_text())
        print(sha(PACKED.read_bytes()), Counter(arm for items in result.values() for arm in items))
    elif args.action == 'eligible':
        result = eligible(frame, data)
        raw = compact(result)
        save(RUN, raw, args.write)
        print(sha(raw), len(raw), Counter(arm for denied in result['workspace_refusals'].values() for arm in denied))
    else:
        raw = compact(jobs(frame, data))
        save(JOBS, raw, args.write)
        print(sha(raw), len(raw))
