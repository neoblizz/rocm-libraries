"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.result --write|--check. Only a public, scored E95 disclosure."""

import argparse
from copy import deepcopy
from statistics import median

from cpu11 import acquisition, contrast, crosscheck, evaluate, heldout, receipts, registration, supply, venue, wire
from cpu11.qualification import BURST, stamp
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha
from perfwave9.panel import compact


E96 = '91274cfb63f9dbdcfe405ac3b20970e1aeab9995'
PREFIX = 'graph/eval11/w-'
SCORE = supply.OUT / 'w-score.json'
EDIT = heldout.EDIT.with_name('codex-cpu11-w-result.json')


def disclosure(source, admission, prior):
    path = 'polymorphic-tensile/' + PREFIX + 'score.json'
    require(git('ls-tree', '--name-only', acquisition.EVAL, '--', path) == path, 'no public W score')
    pin = git('log', '-1', '--diff-filter=A', '--format=%H', acquisition.EVAL, '--', path)
    permission = parse(supply.blob(pin, PREFIX + 'reveal.json'))
    peer = permission['all_registered']['W']['codex-cpu11']
    publication = permission['commitment']
    seal = publication['revision']
    git('merge-base', '--is-ancestor', E96, seal)
    git('merge-base', '--is-ancestor', seal, pin)
    private = ['polymorphic-tensile/' + PREFIX + suffix for suffix in ('trace.json', 'labels.jsonl', 'score.json')]
    require(seal != pin and not git('ls-tree', '--name-only', seal, '--', *private) and
            publication['branch'] == acquisition.EVAL and stamp(publication['pushed']) <= venue.committed(pin) and
            peer['revision'] == acquisition.W3C and peer['sha256'] == source.evidence['forecast']['sha256'] and
            peer['pushed'] == source.evidence['pushed'], 'missing prior commitment or W3c witness')
    digest = supply.blob(seal, PREFIX + 'commitment.json')
    identity = dict(schema='eval11/commitment/1', panel='W', file=PREFIX + 'labels.jsonl',
                    receipt_revision=receipts.E95, receipt_sha256=admission['release']['sha256'],
                    timing_revision=receipts.B34, command_sha256=prior['sha256'],
                    forecast_sha256={'codex-cpu11': peer['sha256']})
    require(digest == supply.blob(pin, PREFIX + 'commitment.json') and identity.items() <= parse(digest).items(),
            'amended or different label seal')
    labels = supply.blob(pin, PREFIX + 'labels.jsonl')
    require(sha(labels) == parse(digest)['labels_sha256'], 'W label commitment violated')
    raw = supply.blob(pin, PREFIX + 'trace.json')
    score = supply.blob(pin, PREFIX + 'score.json')
    report = parse(score)
    expected = dict(labels_sha256=sha(labels), trace_sha256=sha(raw), release_sha256=identity['receipt_sha256'],
                    forecasts=identity['forecast_sha256'], receipt_commit=receipts.E95, commitment_commit=seal,
                    timing_revision=receipts.B34, gate_fingerprint_changes=[])
    require(report['source'] == expected and report['panel'] == 'W' and report['bodies'] == heldout.PRIMARY['n'],
            'evaluator score cites different evidence')
    ledger = supply.blob(pin, receipts.LEDGER).splitlines()
    entry, = [parse(line) for line in ledger if b'eval11_score' in line and parse(line).get('panel') == 'W']
    require(entry['sha256'] == sha(score) and expected.items() <= entry.items(), 'different evaluator ledger')
    evidence = dict(expected, release=pin, score_sha256=sha(score), commitment_pushed=publication['pushed'],
                    panels=sorted(permission['all_registered']))
    return parse(raw), labels, report, evidence


def custody(source, frame, prior, evidence):
    authority = frame['authority']
    issued = stamp(authority['pushed'])
    require(authority['revision'] == receipts.E95 and authority['branch'] == acquisition.EVAL and
            venue.committed(receipts.E95) <= issued <= stamp(frame['publication']['pushed']), 'B34 before E95')
    transport = frame['transport']
    tip = transport['revision']
    jobs = receipts.trace(source, frame, tip, 'timed', prior, issued)
    heads = frame['submitted_from']
    require(heads.keys() == {item['prior']['submitted_from'] for item in jobs.values()}, 'unwitnessed submissions')
    for job in jobs.values():
        revision = job['prior']['submitted_from']
        seen = heads[revision]
        require(seen['revision'] == revision and seen['branch'] == BURST and
                venue.committed(revision) <= stamp(seen['pushed']) <= stamp(job['start']), 'late submission witness')
    packet = [[phase, row['id'], row['raw_transcript']] for phase in wire.EVENTS for row in frame['records'][phase]]
    require(transport['branch'] == BURST and transport['sha256'] == sha(encode(packet)) and
            transport['sha256'].encode() in supply.blob(tip, 'notes/codex-burst11.md') and
            max(stamp(job['end']) for job in jobs.values()) <= stamp(transport['pushed']) <=
            stamp(evidence['commitment_pushed']), 'different or late transport seal')
    return dict(timed=prior, timing_jobs=jobs, transport=tip, transport_sha256=transport['sha256'],
                authority_pushed=authority['pushed'], timing_pushed=frame['publication']['pushed'])


def observations(source, gates, records):
    labels, natural = [], []
    for index, (case, job) in enumerate(zip(source.plan['rows'], source.jobs, strict=True)):
        key = case['id']
        label = dict(case=key, uid=case['uid'], body=case['body'], code=case['code'], problem=case['problem'],
                     logic_file=case['file'], index=case['index'])
        for phase in wire.EVENTS:
            row = records[phase][index]
            decoded, _ = receipts.decode(case, source.proofs[case['index']], row, source.commands['binding'], phase)
            require(all(decoded[field] == gates[key][field] for field in ('header', 'packets', 'gates', 'identity',
                                                                         'uid', 'index', 'image')), 'gate drift')
            label[phase] = contrast.measure(case, decoded)
            observed = crosscheck.observation(decoded, job['order'][phase], label[phase])
            if phase == 'first':
                natural.append(observed)
        labels.append(label)
    return labels, natural


def compare(score, published):
    common = {name: value for name, value in score.items() if name != 'contrasts'}
    require(common.items() <= published.items() and published['contrasts'].keys() == set(wire.PAIRS), 'W score drift')
    for pair, result in score['contrasts'].items():
        require(result.items() <= published['contrasts'][pair].items(), 'different W score: ' + pair)


def assess(source, labels, natural, published):
    first, repeat = [{item['case']: item[phase] for item in labels} for phase in wire.EVENTS]
    score = evaluate.evaluate(source.plan['rows'], source.prices, first, repeat, registration.BOOTSTRAP)
    estimates = [source.prices[key]['contrasts']['B/N']['log_ratio'] for key in source.plan['replicate']]
    crosscheck.primary(natural, estimates, score)
    compare(score, published)
    panel = contrast.panel(first, repeat)
    diagnostics = {}
    for pair in wire.PAIRS:
        values = [row[pair] for row in panel['rows'].values()]
        floors = {name: median(entry[name] for entry in values) for name in ('within', 'between', 'floor')}
        gains = sum(entry['resolved'] and entry['log_ratio'] < 0 for entry in values)
        confirmed = sum(entry['both'] and entry['log_ratio'] < 0 for entry in values)
        diagnostics[pair] = dict(median_floors=floors, resolved_faster=gains, confirmed_faster=confirmed)
    return dict(score, diagnostics=diagnostics)


def decision(source, result):
    edit = deepcopy(source.edit)
    scores = result['score']
    fields = ('median_log', 'median_log_ci95', 'median_abs_gap', 'resolved', 'both')
    observed = {pair: {name: item[name] for name in fields} for pair, item in scores['contrasts'].items()}
    edit['evidence'][str(SCORE.relative_to(ROOT))] = sha(encode(result))
    edit['evidence'][str(heldout.EDIT.relative_to(ROOT))] = source.evidence['graph']['sha256']
    edit['measured_delta'] = dict(
        status='held_out', units='ln(after/before), positive slower; first and repeat separately',
        primary=scores['comparison'], controls_clear=scores['controls_clear'], vetoes=scores['control_failures'],
        passed=scores['passed'], n=len(source.prices), contrasts=observed,
        total=scores['margins']['all'], evaluator=result['disclosure'], forecast=acquisition.W3C,
        scope='Single-start only. Guarded contrasts are diagnostic only and invalid for identification on a veto. '
              'Order is not L2 traffic. Not a stagger-removal or USO recovery.',
        new_weight=None, dispatch=False)
    return edit


def run(write):
    source = acquisition.preflight()
    gates, admission = receipts.release(source)
    prior = receipts.timing(source, admission)
    frame, raw, report, evidence = disclosure(source, admission, prior)
    timing = custody(source, frame, prior, evidence)
    labels, natural = observations(source, gates, frame['records'])
    require(b''.join(map(compact, labels)) == raw, 'reconstructed labels differ')
    score = assess(source, labels, natural, report)
    result = dict(schema='cpu11/w-score/1', panel='W', units=report['units'], evidence=source.evidence,
                  admission=admission, timing=timing, disclosure=evidence, score=score)
    edit = decision(source, result)
    publish(SCORE, encode(result), write)
    publish(EDIT, encode(edit), write)
    print('W first-pass gaps:', score['comparison'], 'controls clear:', score['controls_clear'], 'pass:', score['passed'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    run(parser.parse_args().write)
