#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m tcov11.audit [--write --ledger]. No builds, labels or timing."""

import argparse
from collections import Counter, defaultdict

from cover11 import admit, census as base, releases, residual
from eval10 import library, panel
from ga3_10.roster import blob
from graph_origami.evidence import parse, require, sha, verified
from perfwave9 import inventory
from perfwave9.panel import compact, save, uid_number
from tcov11 import census


PIN = '919a30a067d'
REASONS = (base.TYPES, base.PASS, base.AUX, 'different_epilogue_abi', 'converted_mfma_type', 'not_strided_dense')


def population():
    original = verified(base.prior.OUTPUT, PIN)
    current = verified(base.OUTPUT, PIN)
    catalog = parse(current)
    require(sha(original) == catalog['baseline_sha256'] == library.CENSUS and catalog['tree'] == base.prior.TREE,
            'different logic population')
    names, panels, ledgers = set(), {}, {}
    for group in ('L', 'L2'):
        frame = panel.plan(group)
        names.update(row['logic_file'] for row in frame['rows'])
        panels[group] = panel.REGISTRATIONS[group][2]
    require(len(names) == 26 and all(catalog['files'][path]['reason'] == base.PASS for path in names),
            'different phase-10 coverage')
    for group, extension in admit.EXTENSIONS.items():
        admission = parse(verified(base.OUT / (group.lower() + '-admission.json'), PIN))
        raw = blob(f'graph/eval11/{group.lower()}-plan.json', admission['peer'])
        require(sha(raw) == admission['plan_sha256'], 'changed registration')
        panels[group] = sha(raw)
        frame = parse(raw)
        proof = verified(base.OUT / (extension + '-exclusions.json'), PIN)
        report = parse(proof)
        require(report['source'] == sha(current) and frame['history']['proof_ledger_sha256'] == sha(proof),
                'wrong proof ledger')
        ledgers[extension] = sha(proof)
        releases_seen = {'gfx942/GridBased/' + table['file'] for item in report['releases'].values()
                         for table in item['tables'].values()}
        require({row['logic_file'] for row in frame['rows']} == releases_seen, 'file missing from registration')
        names.update(releases_seen)
        if group in ('L6', 'L7'):
            require(len(names) == (115 if group == 'L7' else 114), 'changed cumulative file coverage')
    files = {path: item for path, item in catalog['files'].items() if item['reason'] in REASONS and path not in names}
    evidence = dict(source_sha256=sha(current), phase10_sha256=sha(original), panels=panels, ledgers=ledgers,
                    history_sha256=admit.HISTORY, through_l6=len(names) - 1, through_l7=len(names))
    return files, parse(original)['files'], evidence


def source_gate(entry, problem):
    reason = entry['reason']
    if reason == base.AUX:
        if problem['Gradient']:
            return 'gradient_' + problem['BiasSrc'], 'secondary:gradient_requires_X2g_BF16_B_no_E'
        require(problem['UseE'], 'unexpected auxiliary ABI')
        return 'auxiliary_E', 'secondary:UseE'
    if reason != base.TYPES:
        return reason, 'eval10.census.reason:' + reason
    left, right, dest = entry['dtype'].split('/')
    if {left, right} == {'f8n', 'f16'}:
        return 'mixed_half', 'classify:both_inputs_must_be_FNUZ'
    if left == 'i8':
        require(right == dest == 'i8', 'unexpected integer triple')
        return 'int8_dest', 'secondary:i8_requires_i32_output'
    if left in ('f64', 'c32', 'c64'):
        return left, 'inventory.TOKEN:no_' + left
    require({left, right} <= releases.FP8, 'unclassified operand pair')
    if entry['family'] == 'Equality':
        if releases.classify(problem) or releases.secondary(problem):
            return 'fp8_equality_matching_ABI', 'groups:GridBased_only'
        return 'fp8_equality_other_ABI', 'groups:GridBased_only'
    require(not (releases.classify(problem) or releases.secondary(problem)), 'missed admitted type')
    if residual.category(entry, problem) == 'explicit_mixed_mac_equals_storage':
        return 'explicit_mixed_FN', 'classify:joint_DataType_not_DataTypeA'
    if problem.get('OutputAmaxD'):
        return 'fp8_amax', 'classify:OutputAmaxD'
    if problem.get('UseE'):
        return 'fp8_E', 'classify:UseE'
    require(problem['Gradient'] and problem['BiasSrc'] == 'B', 'unclassified FNUZ ABI')
    return 'fp8_gradient_B', 'classify:Gradient'


def check_release(job, details, blocked, expected):
    header, kernels, choices = library.source(job)
    path = 'gfx942/Equality/' + header['file']
    require(header == expected and header['source'] == details['source'] and header['keys'] == details['keys'],
            'serialized directory mismatch')
    modes = library.modes(base.prior.BASE / path)
    reasons, bare, conflicts, schedules = (Counter() for _ in range(4))
    witnesses = {}
    for shape, index in choices:
        item = kernels[index]
        recipe = item['recipe']
        empty = defaultdict(set)
        for history, counts in ((empty, bare), (blocked, reasons)):
            first = library.schedule(item, history, modes[item['logic_index']])
            counts[first or library.candidate(shape, item, history)[0]] += 1
        rows, cols, batches, depth = shape
        identity = dict(uid=str(uid_number(recipe['uid'])), symbol=recipe['symbol_sha256'], body=item['abi']['body'],
                        problem=f'gfx942|{rows}|{cols}|{depth}|{batches}')
        hits = '+'.join(key for key, value in identity.items() if value in blocked[key])
        if hits:
            conflicts[hits] += 1
            witnesses.setdefault(hits, identity)
        if first in ('unsupported_schedule', 'matrix_or_workgroup'):
            size = recipe['size']
            schedules[f"GSU={size['globalSplitU']},XCCGroup={size['workGroupMappingXCCGroup']},threads={item['threads']}"] += 1
    for group in ('l', 'l2'):
        screen = parse(verified(panel.OUT / (group + '-screen.json'), PIN))['files'][path]
        require(reasons == sum((Counter(counts) for counts in screen['by_stratum'].values()), Counter()),
                'first-refusal counts differ from L or L2')
    require(sum(reasons.values()) == sum(bare.values()) == len(choices) == details['keys'], 'missed release key')
    details.update(serialized=True, bindable_now=bool(bare['eligible']), fresh_keys=reasons['eligible'],
                   class_name='serialized_equality', screen=reasons, ignoring_history=bare,
                   collision_keys=conflicts, first_collision=witnesses, schedule_witnesses=schedules,
                   reason='never_drawn' if reasons['eligible'] else 'exclusion_closure' if bare['eligible']
                   else 'frozen_schedule_or_shape')


def summarize(files):
    return dict(files=len(files), exact_keys=sum(item['keys'] for item in files.values()),
                solutions=sum(item['solutions'] for item in files.values()),
                bindable_files=sum(item['bindable_now'] for item in files.values()),
                bindable_keys=sum(item.get('ignoring_history', {}).get('eligible', 0) for item in files.values()),
                fresh_keys=sum(item['fresh_keys'] for item in files.values()))


def audit():
    source, original, evidence = population()
    files = {}
    for path, entry in source.items():
        raw = (base.prior.BASE / path).read_bytes()
        require(sha(raw) == original[path]['sha256'], 'unbound YAML: ' + path)
        problem, _, exact = base.sections(raw)
        require(base.axes(problem) == (entry['dtype'], entry['layout']) and
                entry['keys'] == original[path]['keys'] == exact.count(b'\n- - ') and
                base.prior.reason(problem, original[path]['dtype']) == entry['reason'], 'source mismatch')
        category, guard = source_gate(entry, problem)
        files[path] = dict(source=sha(raw), first_reason=entry['reason'], reason=guard, class_name=category,
                           dtype=entry['dtype'], layout=entry['layout'], family=entry['family'], keys=entry['keys'],
                           solutions=entry['solutions'], serialized=False, bindable_now=False, fresh_keys=0)
    peer = parse(verified(base.OUT / 'l7-admission.json', PIN))['peer']
    raw = blob('graph/eval11/history.json', peer)
    require(sha(raw) == admit.HISTORY, 'wrong exposure history')
    blocked = {key: set(values) for key, values in parse(raw)['keys'].items()}
    expected = panel.plan('L')['releases']
    for job in inventory.tables(library.EXTRA):
        header = expected[job[0]]['tables'][job[2]]
        path = 'gfx942/Equality/' + header['file']
        if path in files:
            check_release(job, files[path], blocked, header)
    require(len(files) == 210 and all(row['serialized'] == (row['first_reason'] == base.PASS) for row in files.values()),
            'incomplete residual census')

    def groups(axis):
        return {value: summarize({name: row for name, row in files.items() if row[axis] == value})
                for value in {row[axis] for row in files.values()}}

    return dict(schema='tcov11/residual/1', pin=PIN, evidence=evidence, totals=summarize(files), files=files,
                by_class=groups('class_name'), by_first_reason=groups('first_reason'), by_guard=groups('reason'),
                units='One row per uncovered ExactLogic file in scope. Serialized means present in a frozen directory. '
                      'Bindable means at least one legal strict split ignoring history. Fresh also requires disjointness. '
                      'The through-L2 exposure subset already removes all legal keys; later closures cannot add supply.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    report = audit()
    save(census.RESIDUAL, compact(report), args.write)
    print(sha(compact(report)), report['totals'])
    for name, item in sorted(report['by_class'].items()):
        print(name, item['files'], item['solutions'], item['exact_keys'], item['bindable_keys'], item['fresh_keys'])
    if args.ledger:
        census.ledger('T0', census.RESIDUAL, report['units'], **report['totals'])
