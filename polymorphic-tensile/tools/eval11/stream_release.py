"""Usage: masked PYTHONPATH=tools python3 -B -m eval11.release L15 --issue codex-sk11=REVISION."""

from pathlib import Path

from eval10 import gate
from eval10.timed import REGISTRY, blob
from eval11 import blind, release
from eval11.blind import path
from eval11.release import canonical, parse, sha
from perfwave9.worker import ROOT, digest, output, require


OWNER = 'codex-sk11'
PREFIX = 'polymorphic-tensile/graph/sk11/'
GATE = '08307130c5ad137eb05a2705084809f0f0543816'
METHODS = ['F0', 'zero']


def read(name):
    return gate.read(path('L15', name + '.json'))


def check_bill(row, item, arms, bill):
    require(all(row[key] == bill[key] for key in ('uid', 'body', 'kind')) and bill['hints'] == [0, 0]
            and not bill.get('abstain') and bill['F0'] and item['bill_sha256'] == sha(canonical(bill))
            and item['caveat'] == bill['caveat'] and all(item[method] == bill[method] for method in METHODS),
            'K4 bill changed or not defined')
    for arm, parts in [('S', row['parts']), ('T', 1)]:
        cost, packet = bill['endpoints'][arm], arms[arm]
        require(item['cycles'][arm] == [cost['cycles']] and cost['parts'] == parts and packet['gsu'] == 0
                and all(cost[key] == packet[key] for key in ('budget', 'workspace', 'grid', 'reduction'))
                and cost['calls'] == len(packet['launches'])
                and cost['packets'] == [launch['sha'] for launch in packet['launches']], 'K4 endpoint changed')


def original(document):
    """Local only. Compare directly with all-prices.json, never a new Origami invocation."""
    frame, arms = read('plan'), read('packets')
    pin = frame['price_revision']
    frozen = blob(pin, PREFIX + 'freeze.json')
    prices = blob(pin, PREFIX + 'prices.json')
    summary = parse(prices)
    raw = (Path.home() / 'pt-data' / OWNER / 'all-prices.json').read_bytes()
    require(sha(frozen) == frame['freeze_sha256'] == parse(blob(pin, REGISTRY))[PREFIX + 'freeze.json']['sha256']
            and sha(prices) == parse(frozen)['prices_sha256'] == document['source']['prices_sha256']
            and sha(raw) == summary['all_sha256'] == frame['all_sha256']
            and document['graph_paths'] == {'gsu_strict': summary['path']}, 'wrong pre-existing freeze')
    bills = parse(raw)
    require(len(bills) == 3093 and len(document['rows']) == len(frame['rows']) == 256, 'incomplete K4 projection')
    for row in frame['rows']:
        case = row['id']
        check_bill(row, document['rows'][case], arms[case], bills[case])
    coverage = {key: {field: counts[field] for field in ('cases', 'priced', 'no_ab_hints', 'abstain')}
                for key, counts in summary['supply'].items()}
    return dict(coverage=coverage, prices_sha256=sha(prices), all_sha256=sha(raw),
                rows_sha256=sha(canonical(document['rows'])))


def witness(peers):
    document = release.frozen(OWNER, 'L15', peers[OWNER])
    source = read('plan')['price_revision']
    output('git', 'merge-base', '--is-ancestor', source, peers[OWNER]['revision'])
    output('git', 'merge-base', '--is-ancestor', blind.STREAM_PIN, GATE)
    for name in ('plan', 'jobs', 'screen', 'packets', 'gate'):
        file = path('L15', name + '.json')
        require(file.read_bytes() == blob(GATE if name == 'gate' else blind.STREAM_PIN,
                                          file.relative_to(ROOT.parent)), 'registered bytes amended')
    return dict(k4=release.push('origin/pt/' + OWNER, source), admission=release.push(blind.OWN, GATE),
                projection=original(document))


def project(frame, document, registration):
    config, arms = read('jobs'), read('packets')
    require(document['schema'] == 'sk11/held/1' and document['cohort'] == frame['cohort'] == 'L15'
            and document['methods'] == METHODS and document['primary'] == frame['primary']
            and document['ordered_ids_sha256'] == frame['ids_sha256'] and not document.get('refusals')
            and document['registration'] == registration['revision'] == blind.STREAM_PIN
            and document['gate_commit'] == registration['admission']['revision'] == GATE
            and all(document[name + '_sha256'] == digest(path('L15', name + '.json'))
                    for name in ('plan', 'jobs', 'screen', 'packets', 'gate'))
            and all(document[key] == frame[key] for key in ('price_revision', 'freeze_sha256', 'all_sha256', 'caveat')),
            'different L15 protocol or evidence')
    require(config['jobs'].keys() == arms.keys() == document['rows'].keys() == {row['id'] for row in frame['rows']}
            and len(arms) == 256 and config['replicate'] == frame['replicate'] and len(frame['replicate']) == 26,
            'incomplete L15 population')
    projected = {}
    for row in frame['rows']:
        case = row['id']
        job, item = config['jobs'][case], document['rows'][case]
        require(row['parts'] > 1 and item['target_parts'] == 1 and item['caveat'] == frame['caveat']
                and item['packets_sha256'] == job['packets_sha256'] == sha(canonical(arms[case]))
                and sha(job['command'].encode()) == row['command_sha256']
                and all(item[key] == row[key] for key in ('row_sha256', 'command_sha256', 'code_object', 'code', 'kind')),
                'not the serialized L15 arm pair')
        identity = dict(row, ga=4, natural=row['parts'], cell={'dtype': 'f64'})
        vector = release.check_identity(identity, item, METHODS)
        require(vector == [item[method]['delta_pct'] for method in METHODS] and
                item['F0']['delta_cycles'] == item['cycles']['T'][0] - item['cycles']['S'][0], 'K4 delta changed')
        projected[case] = dict(zip(METHODS, vector))
    proof = registration['projection']
    require(proof['all_sha256'] == frame['all_sha256'] and proof['rows_sha256'] == sha(canonical(document['rows']))
            and proof['prices_sha256'] == document['source']['prices_sha256'], 'uncertified K4 values')
    return projected


def contract(peers, registration, staged):
    frame, screen, admission = read('plan'), read('screen'), read('gate')
    require(peers.keys() == {OWNER} and frame['forecasts'] == {OWNER: 'all'}
            and registration['branch'] == registration['admission']['branch'] == blind.OWN
            and registration['k4']['branch'] == peers[OWNER]['branch'] == 'origin/pt/' + OWNER
            and registration['k4']['revision'] == frame['price_revision'], 'wrong L15 publisher')
    events = [release.chronology(entry) for entry in (registration['k4'], registration, registration['admission'],
                                                      peers[OWNER])]
    require(all(first[1] <= second[0] for first, second in zip(events, events[1:])), 'wrong L15 freeze order')
    blind.stream_gate(admission, read('jobs')['jobs'])
    require(staged['graph/eval11/l15-jobs.json'] == blind.STREAM_JOBS and screen['components'] == 256
            and screen['hits'] == dict.fromkeys(('uid', 'symbol', 'body', 'code', 'problem'), 0)
            and screen['evidence']['plans']['L12']['n'] == 84 and admission['snapshot'] ==
            {str(file.relative_to(ROOT)): staged[str(file.relative_to(ROOT))] for file in blind.files('L15')},
            'L15 admission or exclusions changed')
    document = release.frozen(OWNER, 'L15', peers[OWNER])
    prices = project(frame, document, registration)
    return dict(schema='eval11/release/1', panel='L15', decision='released', registration=registration, peers=peers,
                plan_sha256=document['plan_sha256'], packets_sha256=frame['packets_sha256'], staged=staged,
                replicate=frame['replicate'], primary=frame['primary'], secondary=frame['secondary'], methods=METHODS,
                rows=prices, caveat=frame['caveat'], graph_path=document['graph_paths']['gsu_strict'])


def edit(receipt, measured):
    stem = 'graph/eval11/l15-'
    names = ['plan', 'screen', 'jobs', 'packets', 'gate', 'release']
    if measured:
        names.extend(['commitment', 'reveal', 'trace', 'score'])
    return dict(schema='eval11/edit/1', architecture='gfx942', panel=stem + 'plan.json', parent='codex-sk11-workspace',
                regime='Double SK3, USO1, dense batch 1, no A/B hints; 304 CUs, 750 W; native F0 defined only',
                nodes=['WorkspaceBudget', 'StaticGrid', 'StreamK', 'USO', 'PartialReduction', 'OutputConversion', 'TIME'],
                edges=['req:WorkspaceBudget->StaticGrid', 'req:USO->StaticGrid', 'derive:StaticGrid->PartialReduction',
                       'codegen:PartialReduction->OutputConversion', 'perf:StaticGrid->TIME',
                       'perf:PartialReduction->TIME', 'perf:OutputConversion->TIME'], structural_changes=[],
                ops=dict(workspace='256 MiB to 0: p>1 to 1; remove partial reduction and parallel-only conversion',
                         fixed='Same problem, main, UID, tile, DepthU, WGM and USO1. GSU remains 0 on S and T.'),
                predicted_delta=dict(file=stem + 'release.json', sha256=sha(canonical(receipt)),
                                     key='rows[case][method]', units='100 * (T / S - 1)', methods=METHODS,
                                     path=receipt['graph_path'], original=receipt['registration']['k4']['revision'],
                                     backend='Origami static_region_model; ' + receipt['caveat']),
                measured_delta=measured, evidence=[stem + name + '.json' for name in names] + ['notes/codex-eval11.md'],
                recovery=dict(cost='Removal avoids S workspace and conversion but also loses split parallelism.',
                              decision='No activation, substitution, fitting, or dispatch change.'))
