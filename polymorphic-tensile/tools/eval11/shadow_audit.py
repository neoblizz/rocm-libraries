#!/usr/bin/env python3
"""Usage: masked python3 -B -m eval11.shadow_audit seal TRANSPORT_PIN | reveal | score [--write]. Push between steps."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from eval10.release import origin_push
from eval11 import audit, release, score, shadow_forecast, shadow_plan, shadow_raw, shadow_release, shadow_score
from eval11 import shadow_trace
from eval11.registry import DATA, path
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from perfwave9.worker import PTQ


PRIVATE = DATA / 'w-timed1'
COMMITMENT = path('W', 'commitment.json')
LABELS = path('W', 'labels.jsonl')
TRACE = path('W', 'trace.json')
REVEAL = path('W', 'reveal.json')
REPORT = path('W', 'score.json')
DISCLOSURE = 'ca1942c3d268535e9f7c7b233b87346b2f53abe3'


def chronology(receipt, authority, command):
    gate = parse(verified(shadow_raw.GATE, authority['revision']))
    end = shadow_raw.stamp(gate['chunks'][-1]['end'])
    issued = release.chronology(authority)[1]
    peer = receipt['peers'][shadow_forecast.OWNER]
    require(end <= issued.timestamp() and release.chronology(peer)[1] <= issued <= release.chronology(command)[1]
            and authority['branch'] == release.OWN and command['branch'] == shadow_plan.BURST,
            'W command must follow approval, forecast and every gate')


def commitment(trace, receipt, raw):
    return dict(schema='eval11/commitment/1', panel='W', file=LABELS.relative_to(ROOT).as_posix(), labels_sha256=sha(raw),
                timing_revision=trace['publication']['revision'], command_sha256=trace['command_sha256'],
                receipt_revision=trace['authority']['revision'], receipt_sha256=sha(compact(receipt)),
                forecast_sha256={owner: peer['sha256'] for owner, peer in receipt['peers'].items()})


def replay(trace, receipt, pin):
    require(trace['authority']['revision'] == pin, 'wrong evaluator receipt')
    chronology(receipt, trace['authority'], trace['publication'])
    windows = shadow_trace.validate(trace, receipt, pin)
    frame, _, _ = shadow_forecast.inputs()
    with shadow_score.observer() as method:
        labels = shadow_score.labels(frame, trace['records'], method)
    raw = b''.join(map(compact, labels))
    require(max(len(raw), len(compact(trace))) < 5_000_000, 'oversized W evidence')
    return raw, commitment(trace, receipt, raw), windows


def seal(transport_pin):
    require(not any(file.exists() for file in (PRIVATE, COMMITMENT, TRACE, LABELS, REVEAL, REPORT)), 'W already sealed')
    pin, receipt = shadow_release.check()
    authority = release.push(release.OWN, pin)
    publication = origin_push(shadow_plan.BURST, shadow_trace.B34)
    transport = origin_push(shadow_plan.BURST, transport_pin)
    git('merge-base', '--is-ancestor', shadow_trace.B34, transport['revision'])
    chronology(receipt, authority, publication)
    shadow_forecast.witness()
    trace = dict(shadow_raw.collect('timed', publication), authority=authority)
    heads = {chunk['prior']['submitted_from'] for chunk in trace['chunks']}
    trace['submitted_from'] = {head: publication if head == shadow_trace.B34 else origin_push(shadow_plan.BURST, head)
                               for head in sorted(heads)}
    trace['transport'] = dict(transport, sha256=shadow_trace.transport(trace['records']))
    raw, record, _ = replay(trace, receipt, pin)
    PRIVATE.mkdir(mode=0o700)
    save(PRIVATE / 'labels.jsonl', raw, True)
    save(PRIVATE / 'trace.json', compact(trace), True)
    save(COMMITMENT, compact(record), True)
    print('W labels SHA-256', record['labels_sha256'])


def reveal():
    permission = audit.permission('W')
    pin, receipt = shadow_release.check()
    trace = parse((PRIVATE / 'trace.json').read_bytes())
    repeat = shadow_raw.collect('timed', trace['publication'], trace['submissions'])
    require(trace == dict(repeat, authority=trace['authority'], submitted_from=trace['submitted_from'],
                          transport=trace['transport']), 'private W acquisition changed')
    raw, record, _ = replay(trace, receipt, pin)
    require(verified(COMMITMENT, 'HEAD') == compact(record) and (PRIVATE / 'labels.jsonl').read_bytes() == raw,
            'W label commitment violated')
    save(REVEAL, compact(permission), True)
    save(TRACE, compact(trace), True)
    save(LABELS, raw, True)
    print('W P7 panels', len(permission['all_registered']), 'labels SHA-256', sha(raw))


def disclose(write):
    permission = parse(REVEAL.read_bytes())
    committed = permission['commitment']
    pin, receipt = shadow_release.check()
    trace = parse(TRACE.read_bytes())
    raw, record, windows = replay(trace, receipt, pin)
    require(committed['branch'] == release.OWN and release.chronology(committed)[1].timestamp()
            >= shadow_raw.stamp(trace['chunks'][-1]['end']) and verified(COMMITMENT, committed['revision'])
            == compact(record) and LABELS.read_bytes() == raw, 'W missing prior digest or changed observation')
    git('merge-base', '--is-ancestor', committed['revision'], release.OWN)
    score.check_witnesses(permission['all_registered'])
    witness = permission['all_registered']['W'][shadow_forecast.OWNER]
    peer = receipt['peers'][shadow_forecast.OWNER]
    require(all(witness[field] == peer[field] for field in ('revision', 'sha256', 'pushed')), 'W P7 peer mismatch')
    prices = release.frozen(shadow_forecast.OWNER, 'W', peer)['rows']
    projection = shadow_forecast.check()['rows']
    frame, _, _ = shadow_forecast.inputs()
    with shadow_score.observer() as method:
        result = shadow_score.evaluate(frame, prices, projection, list(map(parse, raw.splitlines())), method)
    source = dict(labels_sha256=sha(raw), trace_sha256=sha(compact(trace)), release_sha256=record['receipt_sha256'],
                  forecasts=record['forecast_sha256'], receipt_commit=pin, commitment_commit=committed['revision'],
                  timing_revision=record['timing_revision'], gate_fingerprint_changes=[])
    report = compact(dict(result, source=source, windows=windows))
    save(REPORT, report, write)
    measured = dict(file=record['file'], sha256=sha(raw), key='case, first.deltas[contrast].log_ratio',
                    units=result['units'], bodies=result['bodies'], report_sha256=sha(report),
                    primary=result['comparison'], controls_clear=result['controls_clear'], passed=result['passed'],
                    median_log={key: item['median_log'] for key, item in result['contrasts'].items()}, dispatch=False)
    graph = shadow_release.EDIT
    updated = compact(shadow_release.edit(receipt, measured))
    if write:
        require(graph.read_bytes() == compact(shadow_release.edit(receipt)), 'changed prospective W graph')
        graph.write_bytes(updated)
        ledger = dict(kind='eval11_score', panel='W', arch='gfx1201', session='codex-eval11', bodies=result['bodies'],
                      elapsed_s=windows['suite_s'], idle_pct=windows['idle_pct'], evidence=REPORT.relative_to(ROOT).as_posix(),
                      sha256=sha(report), **source, summary='W: B23 HIP 0; 96 first, 96 repeat; no node pooling')
        subprocess.run([PTQ, 'ledger-add', compact(ledger).decode()], check=True)
    require(graph.read_bytes() == updated, 'W graph drift')
    print('W report', sha(report), result['bodies'], 'bodies', result['files'], 'files')
    print('primary', result['comparison'], 'controls clear', result['controls_clear'], 'passed', result['passed'])


def archived_score():
    """Run the unmodified W verifier, including its E95 source checks, against the current public records."""
    git('merge-base', '--is-ancestor', DISCLOSURE, 'HEAD')
    for file in (COMMITMENT, LABELS, TRACE, REVEAL, REPORT, shadow_release.EDIT):
        verified(file, DISCLOSURE)
    with TemporaryDirectory() as directory:
        target = Path(directory) / ROOT.name
        tools = subprocess.check_output(['git', 'archive', DISCLOSURE, 'polymorphic-tensile/tools'], cwd=ROOT.parent)
        subprocess.run(['tar', '-xf', '-', '-C', directory], input=tools, check=True)
        for name in ('graph', 'orchestration'):
            (target / name).symlink_to(ROOT / name, target_is_directory=True)
        env = dict(os.environ, GIT_DIR=git('rev-parse', '--absolute-git-dir'), GIT_WORK_TREE=directory, PYTHONPATH='tools')
        subprocess.run([sys.executable, '-B', '-m', 'eval11.shadow_audit', 'score'], cwd=target, env=env, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='stage', required=True)
    actions.add_parser('seal').add_argument('revision')
    actions.add_parser('reveal')
    actions.add_parser('score').add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.stage == 'seal':
        seal(args.revision)
    elif args.stage == 'reveal':
        reveal()
    elif args.write:
        disclose(True)
    else:
        archived_score()
