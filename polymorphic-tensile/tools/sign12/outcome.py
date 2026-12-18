"""Usage: tools/cover11/cpu.sh python3 -B -m sign12.outcome REVEAL_SHA [--write]. After D17 only."""

import argparse
from math import isclose, isfinite
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from eval10 import audit, gate, report
from eval10.timed import REGISTRY
from eval11 import audit as canonical, registry
from eval11.release import chronology
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from perfwave9 import trace
from perfwave9.panel import compact
from sign12 import bounds, exposed, pricing, score, sg_replay


PEER = 'origin/pt/codex-sweep12p'
PREFIX = 'polymorphic-tensile/graph/codex-sweep12p/sg2-'
FROZEN = ('plan.json', 'kernels.json', 'packets.tsv', 'gate.json', 'jobs.json', 'prices.json', 'screen.json', 'release.json')
DELTAS = exposed.OUT / 'sg2-deltas.jsonl'
SCORE = exposed.OUT / 'sg2-score.json'


def blob(pin, name):
    return subprocess.check_output(['git', 'show', f'{pin}:{PREFIX}{name}'], cwd=ROOT.parent)


def disclosure(revision):
    require(re.fullmatch('[0-9a-f]{11,40}', revision), 'pin the evaluator reveal')
    pin = git('rev-parse', '--verify', f'{revision}^{{commit}}')
    git('merge-base', '--is-ancestor', pin, PEER)
    witness = blob(pin, 'reveal.json')
    reveal = parse(witness)
    prior = reveal['commitment']
    proof = reveal['all_registered']['SG2']
    freeze = proof['release']
    require(reveal['rule'] == 'D17' and prior['branch'] == freeze['branch'] == PEER
            and chronology(freeze)[1] < chronology(prior)[1] and freeze['revision'] != prior['revision'] != pin,
            'no separate evaluator commitments')
    git('merge-base', '--is-ancestor', freeze['revision'], prior['revision'])
    git('merge-base', '--is-ancestor', prior['revision'], pin)
    require(not git('ls-tree', '--name-only', prior['revision'], '--', PREFIX + 'labels.jsonl', PREFIX + 'trace.json'),
            'labels disclosed with commitment')
    registry_raw = subprocess.check_output(['git', 'show', f"{freeze['revision']}:{REGISTRY}"], cwd=ROOT.parent)
    require(parse(registry_raw)[PREFIX + 'release.json']['sha256'] == proof['sha256'], 'missing ptq freeze')
    raw = {name: blob(pin, name) for name in (*FROZEN, 'commitment.json', 'labels.jsonl', 'trace.json', 'score.json')}
    raw['reveal.json'] = witness
    seal = parse(raw['commitment.json'])
    require(raw['commitment.json'] == blob(prior['revision'], 'commitment.json') and seal['panel'] == 'SG2'
            and sha(raw['labels.jsonl']) == seal['labels_sha256'] and sha(raw['release.json']) == proof['sha256']
            == seal['receipt_sha256'] and all(raw[name] == blob(freeze['revision'], name) for name in FROZEN),
            'altered evidence')
    return pin, raw


def strip_annotations(rows):
    original = []
    for row in rows:
        restored = row.copy()
        require(restored.pop('wire') == 'x1' and row['stratum'] == f"g{row['natural']}", 'changed reserve annotation')
        restored['stratum'] = None
        original.append(restored)
    return original


def timing(raw, plan, release):
    evidence, seal, blind = (parse(raw[name + '.json']) for name in ('trace', 'commitment', 'gate'))
    start, end, windows = (evidence[name] for name in ('start', 'end', 'windows'))
    publication = start['publication']
    freeze = parse(raw['reveal.json'])['all_registered']['SG2']['release']
    jobs = parse(raw['jobs.json'])['jobs']
    require(start['mode'] == 'SG2' and start['gpus'] == gate.GPUS and evidence['device'] == blind['device']
            and start['initial'] == end['codes'] == [0] * 8 and start['jobs'] == len(jobs) == len(plan['rows'])
            and start['commit'] == publication['revision'] == seal['timing_revision']
            and start['freeze'] == seal['receipt_sha256'] and start['seal']['revision'] == freeze['revision']
            and start['seal']['pushed'] == freeze['pushed'] and start['jobs_sha256'] == sha(raw['jobs.json'])
            == release['jobs_sha256'] and seal['forecast_sha256'] == start['prices'] == sha(raw['prices.json'])
            == release['prices_sha256'], 'changed price, device or timing jobs')
    trace.metadata([start['before'], end['after']])
    report.check_gates(evidence, blind)
    bracket = audit.chronology(publication, windows, evidence['batches'])
    margin = windows['clock_bracket_s'][0] - chronology(freeze)[1].timestamp()
    require(margin >= 60 and bracket == windows['first_batch_bracket'], 'D13 margin or clock bracket')
    require(registry.replicas(plan['rows'], 'SG2') == plan['replicate'] == release['replicate']
            and canonical.labels(plan, evidence, jobs) == raw['labels.jsonl'], 'cannot regenerate labels')
    return dict(device=evidence['device'], before=start['before'], after=end['after'], margin_s=margin,
                freeze_pushed=freeze['pushed'], first_batch=bracket, replicate=len(plan['replicate']))


def endpoints(raw):
    with TemporaryDirectory() as directory:
        paths = [Path(directory) / name for name in FROZEN[:3]]
        for path in paths:
            path.write_bytes(raw[path.name])
        return [subprocess.check_output([sys.executable, '-B', '-m', module, *paths,
                                         '--power-cap-w', '750', '--cus', '304'], cwd=ROOT)
                for module in ('sign12.pricing', 'model12.pricing')]


def bind_reference(raw, control, archive, prices):
    call = dict(inputs={name: sha(raw[name]) for name in FROZEN[:3]}, output_sha256=sha(control))
    original = parse(control)['rows']
    require(archive['reference_call'] == call and original.keys() == prices.keys() == archive['reference'].keys(),
            'different P1 reference call')
    for case, baseline in original.items():
        item = prices[case]
        require(baseline['predicted_delta'] == item['delta_pct']['P1']
                and all(baseline[key] == item[key] for key in ('packets_sha256', 'uid', 'body', 'problem'))
                and all(baseline['cycles'][arm]['Fp8'] == item['cycles'][arm]['P1'] for arm in 'ST'),
                'different P1 control')
        expected = dict(delta=baseline['delta_pct']['F0'], cycles={arm: baseline['cycles'][arm]['F0'] for arm in 'ST'})
        require(archive['reference'][case] == expected, 'different F0 reference')


def attach(rows, prices, references):
    require(set(prices) == references.keys() == {row['case'] for row in rows}, 'missing endpoint')
    joined = []
    for row in rows:
        price = prices[row['case']]
        control = references[row['case']]
        before, after = (control['cycles'][arm] for arm in 'ST')
        require(all(isfinite(value) and value > 0 for value in (before, after))
                and control['delta'] == 100 * (after / before - 1), 'different F0 bill')
        require(all(row[key] == price[key] for key in ('body', 'uid', 'problem', 'ga', 'natural', 'parts'))
                and dict(price['delta_pct'], F0=control['delta']) == row['predicted_pct']
                and set(price['delta_pct']) == {*score.METHODS, 'zero'}
                and price['delta_pct']['zero'] == 0, 'prices differ from independent release')
        joined.append(dict(row, price=price))
    return joined


def delta(row):
    price = row['price']
    return compact(dict(case=row['case'], uid=row['uid'], body=row['body'], g=row['natural'],
                        predicted_pct=price['delta_pct'], measured_pct=row['observed'], resolved=row['resolved'],
                        abstain=price['abstain'], cycles=price['cycles'], R=price['removed_cycles'], H_us=price['premium_us']))


def describe(rows):
    groups = {'all': rows, 'active': [], 'fallback': [], '2': [], '4': [], '8': []}
    for row in rows:
        groups[str(row['natural'])].append(row)
        groups['active' if row['price']['abstain'] is None else 'fallback'].append(row)
    return {name: sg_replay.describe(group) if group else None for name, group in groups.items()}


def agree(reference, peer):
    paired, contrast = reference['paired'], peer['paired']
    require(peer['panel'] == 'SG2' and peer['seed'] == score.SEED and peer['bodies'] == 1000
            and peer['draws'] == reference['draws'] and reference['primary'] == peer['primary']
            and paired['net'] == contrast['net_hits'] and paired['difference'] == contrast['difference']
            and all(isclose(left, right, rel_tol=0, abs_tol=1e-15) for left, right in
                    zip(paired['interval95'], contrast['interval95'], strict=True))
            and all(peer['secondary'][key] == reference['magnitude'][key] for key in ('difference', 'interval95')),
            'different primary, paired hit contrast or secondary')
    for key, name in (('natural', 'by_class'), ('logic_file', 'by_file')):
        groups = reference['descriptive'][key]
        require(groups.keys() == peer[name].keys() and all(
            values[method] == peer[name][group]['methods'][method]['signs']
            for group, values in groups.items() for method in score.METHODS), 'different descriptive signs')


def replay(revision):
    require(Path('/dev/dxg').samefile('/dev/null'), 'mask HIP before replay')
    pin, raw = disclosure(revision)
    policy = verified(pricing.POLICY, sg_replay.PIN)
    edit = parse(policy)
    plan, release = (parse(raw[name + '.json']) for name in ('plan', 'release'))
    model = git('rev-parse', sg_replay.PIN)
    require(plan['cohort'] == release['panel'] == 'SG2' and plan['primary']['seed'] == score.SEED
            and plan['forecast'] == release['witnesses']['builder']['revision'] == model
            and sha(compact(strip_annotations(plan['rows']))) == edit['holdout']['reserve']
            and sha(raw['plan.json']) == release['plan_sha256']
            and sha(raw['packets.tsv']) == release['packets_sha256'] == plan['packets_sha256'], 'changed plan')
    acquisition = timing(raw, plan, release)
    labels = list(map(parse, raw['labels.jsonl'].splitlines()))
    rows = score.join(plan, release, labels)
    bids, control = endpoints(raw)
    prices = parse(bids)
    archive = parse(raw['prices.json'])
    require(prices['policy_sha256'] == sha(policy) and prices['plan_sha256'] == release['plan_sha256']
            and prices['packets_sha256'] == release['packets_sha256'] and sha(bids) == archive['builder_output_sha256']
            and all(archive[key] == value for key, value in prices.items()), 'unsealed pricing')
    bind_reference(raw, control, archive, prices['rows'])
    joined = attach(rows, prices['rows'], archive['reference'])
    reference = score.summarize(rows)
    agree(reference, parse(raw['score.json']))
    reference['inputs'] = dict(plan=sha(raw['plan.json']), release=sha(raw['release.json']), labels=sha(raw['labels.jsonl']))
    deltas = b''.join(map(delta, joined))
    evidence = dict(pin=pin, prefix=PREFIX, inputs={name: sha(data) for name, data in raw.items()},
                    replay_prices=sha(bids), reference_call=sha(control), score=str(SCORE.relative_to(ROOT)),
                    score_sha256=sha(encode(reference)))
    outcome = dict(schema='sign12/sg2-outcome/1', edit=str(pricing.POLICY.relative_to(ROOT)),
                   model=model, policy_sha256=sha(policy), evidence=evidence, timing=acquisition,
                   deployment=False, selection=False, **{key: edit[key] for key in ('edit_ops', 'regime', 'nodes', 'edges',
                                                                                    'predicted_delta')},
                   measured_delta=dict(rows=str(DELTAS.relative_to(ROOT)), sha256=sha(deltas), n=len(rows),
                                       units='first-pass 100*(T/S-1), negative faster', order=edit['holdout']['ordered_ids']),
                   **{key: reference[key] for key in ('primary', 'paired', 'magnitude', 'historical')},
                   descriptive=describe(joined),
                   convex_envelope=bounds.certificate(joined, bounds.envelope(pricing.Premium().values)))
    return {SCORE: encode(reference), DELTAS: deltas, ROOT / edit['outcome']: encode(outcome)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    for file, data in replay(args.revision).items():
        publish(file, data, args.write)
