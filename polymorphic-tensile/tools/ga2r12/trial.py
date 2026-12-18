"""Usage: from ga2r12.trial import draw, evaluate  # independent phase-13 evaluator only."""

from collections import defaultdict
from math import isclose, isfinite

from eval10 import panel, score
from eval11 import registry, stream_plan
from eval12 import history, screen
from eval12.score import describe, sign_test
from ga2r12.bounds import verification
from graph_origami.evidence import parse, require, sha
from perfwave9.noise import uid_drifts
from perfwave9.panel import compact
from sk11 import fresh


COHORT = 'GA2R13'
METHOD = 'GA2R'
MINIMUM, MAXIMUM = 500, 1000
SEEDS = dict(draw=12001, magnitude=13021, sign=13022, paired_net=13023)
IDENTITY = ('uid', 'symbol', 'body', 'code', 'problem')


def parent(row):
    cell = row['cell']
    return ((row['ga'], row['natural'], row['parts']) == (2, 2, 1) and row['wire'] == 'x1'
            and row.get('allocation') in (None, 'X1-F') and row['scale_ab'] == 'Scalar'
            and row['arch'] == cell['arch'] == 'gfx942' and cell['batch'] == 1
            and {cell['dtype'], cell['dtypeB']} <= {'fp8', 'bf8'} and cell['layoutA'] == 'natural'
            and row['noise_cell'] == 'GA2/g>1')


def draw(candidates, predecessors, catalog):
    """Requires an independently sealed, complete predecessor union and old + new alias catalog."""
    require(screen.SEEDS['SG'] == SEEDS['draw'] and screen.CAPS['removals'] == MAXIMUM, 'SG draw changed')
    require(len({row['id'] for row in candidates}) == len(candidates) and all(map(parent, candidates)),
            'duplicate option or non-X1 removal')
    blocked = {field: set(predecessors[field]) for field in IDENTITY}
    entries = set(map(tuple, catalog))
    numbers = blocked['uid'] | {entry[0] for entry in entries}
    require(all(isinstance(number, str) and number.isascii() and number.isdecimal()
                and not number.startswith('0') and int(number) < 2**64 for number in numbers),
            'expected canonical numeric UID strings for prior and catalog')
    require(all(blocked.values()) and all(stream_plan.keys(row)[:4] in entries for row in candidates),
            'missing predecessors or catalog entries')
    fresh.close(blocked, entries)
    options = [row for row in candidates if fresh.fresh(row, blocked)]
    rows = screen.choose('removals', options, screen.components(entries), set(), set())
    require(MINIMUM <= len(rows) <= MAXIMUM, 'insufficient independent supply; no top-up')
    return dict(cohort=COHORT, abi='abi1', extension='x1', rows=rows, rows_sha256=sha(compact(rows)),
                replicate=registry.replicas(rows, COHORT), joint=history.check(rows, blocked, entries),
                closed=history.digest(blocked))


def registered(plan):
    """Check the supplied registration on both sides of reveal; the full alias audit is still external."""
    rows = plan['rows']
    require((plan['cohort'], plan['abi'], plan['extension']) == (COHORT, 'abi1', 'x1')
            and MINIMUM <= len(rows) <= MAXIMUM and all(map(parent, rows))
            and len({row['id'] for row in rows}) == len(rows) and plan['rows_sha256'] == sha(compact(rows))
            and plan['replicate'] == registry.replicas(rows, COHORT), 'invalid registration')
    identities = list(map(stream_plan.keys, rows))
    require(all(len(set(column)) == len(rows) for column in zip(*identities, strict=True))
            and stream_plan.components(rows, [keys[:4] for keys in identities]) == len(rows)
            and plan['joint'] == dict(components=len(rows), hits=dict.fromkeys(IDENTITY, 0))
            and len(plan['closed']) == 64 and all(char in '0123456789abcdef' for char in plan['closed']),
            'invalid disjointness receipt')
    return rows


def inputs(raw_plan, kernels, packets):
    """Only the independently audited X1 registration may reach the blind forecaster."""
    frame = parse(raw_plan)
    registered(frame)
    require(sha(packets) == frame['packets_sha256'], 'launch stream drift')
    panel.attach_kernels(frame, kernels)
    return frame


def join(plan, quotes, labels):
    """Verify the evaluator's audited first passes; data and publication seals remain evaluator-owned."""
    rows = registered(plan)
    require(quotes.keys() == {row['id'] for row in rows} and len(rows) == len(labels), 'incomplete panel')
    drifts = uid_drifts(dict(case=label['case'], dp_pct=label['observed'], repeat_pct=label['repeat']['observed'])
                        for label in labels if label['repeat'] is not None)
    require(sorted(drifts) == plan['replicate'], 'wrong repeat roster')
    combined = []
    for row, label in zip(rows, labels, strict=True):
        case = row['id']
        quote = quotes[case]
        require(label['case'] == case and all(row[field] == quote[field] for field in IDENTITY)
                and all(row[field] == label[field] for field in ('uid', 'symbol', 'body', 'problem', 'logic_file',
                                                                  'ga', 'natural', 'parts'))
                and label['pair'] == 'ST' and label['launches'] == [2, 1] and label['workspace_bytes'] == [
                    8 * row['tiles'] * row['cell']['MT0'] * row['cell']['MT1'], 0], 'changed plan or launch')
        resolution = score.resolve(case, label['first'], label['repeat'], drifts)
        require(label['observed'] == label['first']['observed'] and label['resolved'] is resolution['resolved']
                and isclose(resolution['between_pp'], label['between_pp'], abs_tol=1e-10), 'changed resolution')
        predictions = {name: quote[name] for name in ('P1', METHOD)}
        require(all(isfinite(value) and value > -100 for value in (*predictions.values(), label['observed']))
                and (quote['abstain'] is None or quote[METHOD] == quote['P1']), 'unpriced row or invalid fallback')
        cell = row['cell']
        group = '/'.join((row.get('allocation') or 'X1', cell['dtype'], cell['dtypeB'], row['out']))
        combined.append(dict(label, predicted_pct=predictions, group=group, abstain=quote['abstain'],
                             elements=cell['M'] * cell['N']))
    return combined


def evaluate(plan, quotes, labels):
    rows = join(plan, quotes, labels)
    magnitude = score.contrast_test(rows, METHOD, 'P1', SEEDS['magnitude'])
    sign = sign_test(rows, METHOD, SEEDS['sign'], prior_gates=True)
    versus_p1 = sign_test(rows, METHOD, SEEDS['paired_net'], against='P1')
    breakdown = {}
    for field in ('logic_file', 'group'):
        groups = defaultdict(list)
        for row in rows:
            groups[row[field]].append(row)
        breakdown[field] = {name: describe(samples) for name, samples in groups.items()}
    return dict(cohort=COHORT, seeds=SEEDS, draws=10000, magnitude=magnitude, sign=sign,
                passed=magnitude['upper_below_zero'] and sign['passed'], paired_net_descriptive=versus_p1,
                verification_descriptive=verification(rows, ('P1', METHOD)),
                abstentions=sum(row['abstain'] is not None for row in rows), all=describe(rows), **breakdown)
