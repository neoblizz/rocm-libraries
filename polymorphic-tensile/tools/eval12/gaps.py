#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m eval12.gaps [--write]. Count unsupported P1 files, never price."""

import argparse
import ast
from collections import Counter, defaultdict
import subprocess

from eval10.timed import blob
from eval12 import census, coverage, forecast, preflight, screen, sg2
from eval12.history import ARTIFACT, BASE, OUT, digest, history, path
from graph_origami.evidence import ROOT, parse, require, sha, unique, verified
from perfwave9 import inventory
from perfwave9.panel import compact, save
from perfwave9.worker import PTQ
from sk11 import fresh


OUTPUT = OUT / 'mi300x-uncovered.json'
EDIT = ROOT / 'graph/edits/codex-eval12-uncovered.json'
FRAME = {'free_size_no_exact_incumbent', 'different_cu_count', 'stream_k_not_static', 'experimental_selector'}
INTERFACES = {'auxiliary_E', 'fp8_E', 'fp8_amax', 'gradient_A', 'gradient_B', 'gradient_D', 'fp8_gradient_B',
              'c32', 'c64', 'not_strided_dense', 'int8_dest', 'converted_mfma_type'}
PREPROOF = {'mixed_half', 'fp8_equality_other_ABI', 'fp8_equality_matching_ABI', 'different_epilogue_abi'}
GUARDS = ['not_static', 'split_schedule', 'unsupported_schedule', 'control_word', 'non_fp32_workspace',
          'matrix_or_workgroup', 'outside_zero_hint_contract', 'other_mbsk_schedule', 'batch', 'allocation_bound',
          'exact_pattern_or_split_depth', 'split_or_logical_workspace', 'padded_workspace', 'input_addressing',
          'synchronizer_capacity', 'outside_frozen_split_counts']


def policy():
    source = blob(forecast.P1, 'polymorphic-tensile/tools/model12/pricing.py')
    spec = blob(forecast.P1, 'polymorphic-tensile/' + forecast.POLICY)
    settings = parse(spec)
    mapping, = [item.value for item in ast.parse(source).body if isinstance(item, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == 'WIRES' for target in item.targets)]
    wires = sorted(key.value for key in mapping.keys)
    require(settings['ga2_other'] == 'F0' and settings['scope'] ==
            dict(arch='gfx942', cus=304, power_cap_w=750, batch=1, uso=1), 'different P1 domain')
    return dict(pin=forecast.P1, pricing_sha256=sha(source), policy_sha256=sha(spec), wires=wires,
                scope=settings['scope'], includes_ga2_other=settings['ga2_other'])


def close_reservations(blocked, entries, reservation):
    earlier = [row for group in screen.ORDER for _, row in screen.reserved(group)]
    require(len(earlier) == reservation['prior_n'] == 5021, 'missing parent, inactive or quarantined draw')
    fresh.include(blocked, earlier)
    fresh.close(blocked, entries)
    before = digest({key: blocked[key] for key in fresh.packets.KEYS})
    raw = sg2.PRIVATE.read_bytes()
    pending = parse(raw)
    require(before == reservation['closure'] and sha(raw) == reservation['sha256'] and
            len(pending) == reservation['n'] == 1000 and
            sha(compact([row['id'] for row in pending])) == reservation['ordered_ids'], 'different SG2 reservation')
    fresh.include(blocked, pending)
    fresh.close(blocked, entries)
    return dict(e4=len(earlier), e8=len(pending), through_e4=before,
                through_e8=digest({key: blocked[key] for key in fresh.packets.KEYS}))


def indexed_reason(bare, fresh_count, d27_count, callable_wire):
    """Report the first gate leaving no key in a file. Test structural feasibility before exposure."""
    require(set(bare) <= {*GUARDS, 'structural'} and 0 <= d27_count <= fresh_count <= bare.get('structural', 0),
            'unexpected key screen or non-monotone support')
    if not bare.get('structural'):
        terminal, *_ = [name for name in reversed(GUARDS) if bare.get(name)]
        return 'structural', terminal
    if not fresh_count:
        return 'history', 'exhausted'
    if not d27_count:
        return 'cpu_predicate', 'D27_refusal'
    if not callable_wire:
        return 'wire', 'no_P1_binding'
    return 'survivor', None


def indexed(index, manifests, blocked, entries, screens, wires):
    codes = {body: code for _, _, body, code in entries}
    result = {}
    for extension, table in index.items():
        if not table:
            continue
        for job in census.tables(extension, manifests[extension]):
            name, _, prefix = job
            descriptor = manifests[extension][name]['tables'][prefix]
            key = ('gfx942/' + inventory.matching(name) + '/' + descriptor['file']
                   if extension == 'base' else descriptor['path'])
            if key not in table:
                continue
            file, header, items, keys = census.read(extension, job, manifests[extension])
            require(file == key and file not in result and header['table'] == table[file]['table'] and
                    len(keys) == table[file]['keys'], 'wrong coverage index')
            _, bare, legal_cells = census.shortlist(extension, file, items, keys, defaultdict(set), codes)
            rows, counts, cells = census.shortlist(extension, file, items, keys, blocked, codes)
            require(len(rows) == counts['structural'] <= table[file]['leads'] and
                    all(fresh.fresh(row, blocked) for row in rows), 'fresh lead not bound')
            passed = []
            if rows:
                screen_record, accepted = screens[extension]
                check = screen_record['files'][file]
                require(sha(compact(rows)) == table[file]['leads_sha256'] and check['table'] == header['table']
                        and len(rows) == check['tested'], 'changed predicate input')
                passed = [row for row in rows if row in accepted]
                require(len(passed) == check['accepted'] and sum(check['flags'].values()) == 2 * len(rows),
                        'incomplete CPU preflight')
            callable_wire = extension == 'base' or extension in wires
            stage, reason = indexed_reason(bare, len(rows), len(passed), callable_wire)
            result[file] = dict(stage=stage, first_reason=reason, extension=extension, p1_binding=callable_wire,
                                ga_keys=Counter(str(items[index]['recipe']['size']['globalAccumulation'])
                                                for _, index in keys), ignoring_history=bare,
                                legal_by_cell=legal_cells, first_by_key=counts, fresh_by_cell=cells,
                                cpu_d27_by_cell=Counter(row['noise_cell'] for row in passed),
                                fresh_admissible_by_cell=Counter(row['noise_cell'] for row in passed if callable_wire))
    require(set(result) == set().union(*index.values()), 'missed indexed file')
    return result


def preproof(reasons, keys):
    require(sum(reasons.values()) == keys > 0 and not reasons.get('eligible'), 'pre-proof census mismatch')
    detail = next(iter(reasons)) if len(reasons) == 1 else 'multiple_key_guards'
    return dict(stage='preproof', first_reason='unreleased_' + detail, historical_first_by_key=reasons)


def unindexed(file, item, prior, dense, native, capacity, residual):
    if item['reason'] in FRAME:
        return dict(stage='frame', first_reason=item['reason'])
    if file in native:
        row = native[file]
        require(row['keys'] == item['keys'], 'different X3 population')
        if row['refusal'] == 'separate_equality_matcher':
            history_cut = residual['equality'][file]['after']
            require(sum(history_cut['first_reason'].values()) == item['keys'], 'X3 Equality screen gap')
            return dict(stage='matcher', first_reason='no_released_X3_Equality_matcher',
                        historical_first_by_key=history_cut['first_reason'])
        if row['refusal'] == 'additional_output':
            return dict(stage='interface', first_reason='unbound_X3_additional_output',
                        unbound=residual['additional_output'][file]['unbound'])
        record = capacity[row['release']]
        require(not row['refusal'] and not record['eligible'] and record['source'] == row['source'],
                'missing X3 release')
        return preproof(record['by_first_reason'], item['keys'])
    entry = prior[file]
    category = entry['class_name']
    require(not entry['extension'] and item['keys'] == entry['keys'] and category in INTERFACES | PREPROOF,
            'unclassified T2 source')
    if category in PREPROOF:
        result = preproof(dense[file]['reasons'], item['keys'])
    else:
        result = dict(stage='interface', first_reason='unbound_' + category)
        if file in dense:
            result['historical_first_by_key'] = dense[file]['reasons']
    return dict(result, source_class=category, boundary=entry['reason'])


def census_files():
    evidence = {}

    def read(source, revision=BASE):
        raw = verified(source, revision)
        evidence[str((ROOT / source).relative_to(ROOT))] = sha(raw)
        return parse(raw)

    profile = policy()
    population = read(coverage.census.OUTPUT)
    typed = read('graph/cover11/census.json')
    measured = read(coverage.INDEX, 'HEAD')
    require(measured['population_sha256'] == typed['baseline_sha256'] == evidence['graph/eval10/l-census.json'] and
            typed['files'].keys() == population['files'].keys() and set(measured['files']) <= typed['files'].keys(),
            'different logic frame')
    uncovered = typed['files'].keys() - measured['files'].keys()
    require((len(typed['files']), len(uncovered)) == (859, 716), 'different coverage cutoff')
    prior = read('graph/codex-tcov11/residual-outcomes.json')['files']
    dense = unique((key, row) for group in ('equality', 'mixed', 'epilogue', 'converted', 'integer', 'side')
                   for key, row in read(f'graph/codex-tcov11/{group}-dense.json')['files'].items())
    x3 = read('graph/xcov11/source.json')['classes']
    native = unique((key, row) for wire in ('x3s', 'x3f') for key, row in x3[wire]['files'].items())
    capacity = read('graph/xcov11/x3s-capacity.json')['tables']
    residual = read('graph/xcov11/residual-485902289c6.json')
    read(ARTIFACT, 'HEAD')
    blocked, entries, manifests, proof = history()
    index = {}
    for extension in ['base', *census.READERS]:
        report = read(path(extension, 'census.json'), 'HEAD')
        require(report['history'] == proof, 'census closure changed')
        index[extension] = {file: row for file, row in report['files'].items() if file in uncovered}
    for extension in ('x3s', 'x4m'):
        expanded = read(path(extension, 'physical.json'), 'HEAD')
        require(not any(row['leads'] for file, row in expanded['files'].items() if file in uncovered),
                'unaccounted above-cap storage lead')
    read(screen.RECEIPT, 'HEAD')
    exclusions = close_reservations(blocked, entries, read(sg2.OUT, 'HEAD'))
    screens = {}
    for extension, table in index.items():
        if any(row['leads'] for row in table.values()):
            record = read(path(extension, 'd27.json'), 'HEAD')
            require(record['census'] == evidence[f'graph/eval12/{extension}-census.json'], 'different D27 source')
            screens[extension] = preflight.load(extension, 'd27')
    released = indexed(index, manifests, blocked, entries, screens, profile['wires'])
    files = {}
    for file in sorted(uncovered):
        item = typed['files'][file]
        decision = released.get(file) or unindexed(file, item, prior, dense, native, capacity, residual)
        decision.setdefault('cpu_d27_by_cell', {})
        decision.setdefault('fresh_admissible_by_cell', {})
        files[file] = dict(family=item['family'], dtype=item['dtype'], layout=item['layout'], keys=item['keys'],
                           any_fresh_admissible=bool(decision['fresh_admissible_by_cell']), **decision)
    totals = dict(files=len(files), by_family=Counter(item['family'] for item in files.values()),
                  by_stage=Counter(item['stage'] for item in files.values()),
                  by_first_reason=Counter(item['first_reason'] for item in files.values()),
                  indexed=len(released), indexed_keys=sum(files[file]['keys'] for file in released),
                  legal_keys_before_exposure=sum(sum(row['legal_by_cell'].values()) for row in released.values()),
                  indexed_fresh_keys=sum(sum(row['fresh_by_cell'].values()) for row in released.values()),
                  cpu_d27_files=sum(bool(row['cpu_d27_by_cell']) for row in files.values()),
                  fresh_admissible_files=sum(row['any_fresh_admissible'] for row in files.values()))
    return dict(schema='eval12/uncovered/1', denominator=859, covered=143, policy=profile, exclusions=exclusions,
                totals=totals, files=files, evidence=evidence,
                scope='Released exact P1 cells only. F0 fallback included. CPU necessary gates, not live admission.',
                order=['source frame', 'interface or release matcher', 'historical pre-proof availability',
                       'current indexed structural feasibility', 'history through E8', 'D27 CPU', 'P1 bind'],
                structural_order=GUARDS,
                interpretation='First stage leaving no qualifying key. Unreleased tables have no supported route. '
                               'Historical first-by-key counts retain their own cuts, never fresh counts. '
                               'Empty CPU and admissible cell counts are not claims about unbound kernels. '
                               'All covered files, untimed reservations and all prior exclusions remain excluded.')


def publish(write):
    result = census_files()
    raw = compact(result)
    totals = result['totals']
    save(OUTPUT, raw, write)
    edit = dict(schema='eval12/edit/1', architecture='gfx942', regime=result['policy']['scope'],
                ops=['Query reachability of an incumbent GlobalSplitU edit on uncovered files; do not dispatch'],
                structural_changes=[], nodes=['ExactIncumbent', 'GlobalSplitU', 'Predicate', 'P1Binding', 'TIME'],
                edges=['req:ExactIncumbent->GlobalSplitU', 'req:GlobalSplitU->Predicate',
                       'req:Predicate->P1Binding', 'perf:P1Binding->TIME'],
                predicted_delta=None, measured_delta=None, scope='Structural census only. No forecast, fit or timing.',
                evidence=dict(file=str(OUTPUT.relative_to(ROOT)), sha256=sha(raw), summary=totals))
    save(EDIT, compact(edit), write)
    if write:
        event = dict(kind='eval12_census', arch='gfx942', session='codex-eval12', added_coverage=0,
                     evidence=str(OUTPUT.relative_to(ROOT)), sha256=sha(raw),
                     summary=f"{totals['files']} uncovered files; {totals['fresh_admissible_files']} fresh P1 routes")
        subprocess.run([PTQ, 'ledger-add', compact(event)], check=True)
    print(sha(raw), totals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    publish(parser.parse_args().write)
