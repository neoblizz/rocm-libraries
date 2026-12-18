"""Usage: tools/model12/cpu.sh replay [--write | --panel L7] (phase-11 predictions, never scores)."""

import argparse
from collections import Counter
import subprocess

from eval10 import panel
from eval11 import registry, release
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified
from model12 import pricing
from perfwave9.panel import compact


FREEZE = '671aebfb541c9d06cd49a7b6486f2d839fb74770'
RECORD = ROOT / 'graph/edits/codex-model12-regression.json'
PANELS = {'A': 310, 'L3': 2000, 'L4': 2000, 'L5': 2000, 'L6': 1893, 'L7': 384, 'L8': 2000, 'L9': 1927,
          'L11': 405, 'L13': 32, 'L14': 63, 'L15': 256, 'GF': 229, 'W': 96}


def artifact(group, suffix):
    return verified(registry.path(group, suffix), pricing.BASE)


def history(group):
    plan = artifact(group, 'plan.json')
    frame = parse(plan)
    raw = artifact(group, 'release.json')
    receipt = parse(raw)
    released = (receipt['schema'] == 'eval11/gf-release/1' if group == 'GF' else receipt['decision'] == 'released')
    require(released and receipt['panel'] == frame['cohort'] == group
            and sha(plan) == receipt['plan_sha256'] and len(frame['rows']) == PANELS[group], 'phase-11 plan drift')
    documents = {}
    for owner, witness in receipt['peers'].items():
        path = witness['path'].removeprefix('polymorphic-tensile/')
        data = verified(path, witness['revision'])
        require(sha(data) == witness['sha256'], 'changed frozen forecast')
        documents[owner] = parse(data)
    proof = dict(count=len(frame['rows']), plan_sha256=sha(plan), release_sha256=sha(raw),
                 forecasts={owner: item['sha256'] for owner, item in receipt['peers'].items()})
    return frame, receipt, documents, proof


def legacy_pa(frame, packets, reference):
    """Reprice the rejected PA comparator only on its original A/L3 coverage, including A-batch."""
    from add11 import forecast, fp8

    additions, images = fp8.additions(frame, packets)
    reasons = {case: item['native_fallback'] for case, item in reference['rows'].items() if item['native_fallback']}
    rows, components = forecast.calculate(additions, images, reasons, reference['rates'])
    require(sha(components) == reference['components_sha256'] and rows.keys() == reference['rows'].keys(),
            'PA coverage or components changed')
    return rows, forecast.METHODS


def static(group):
    frame, receipt, documents, proof = history(group)
    panel.attach_kernels(frame, artifact(group, 'kernels.json'))
    raw = artifact(group, 'packets.tsv')
    packets = pricing.bind(frame, raw.decode('ascii'))
    proof['packets_sha256'] = sha(raw)
    expected = release.project(frame, proof['plan_sha256'], sha(raw), documents,
                               sha(compact({case: sha(compact(pair)) for case, pair in packets.items()})))
    require(expected == receipt['rows'], 'evaluator projection drift')
    legacy, methods = legacy_pa(frame, packets, documents[release.ADD]) if group in ('A', 'L3') else ({}, [])
    batch_one = [row for row in frame['rows'] if row['cell']['batch'] == 1]
    subset = {row['id']: packets[row['id']] for row in batch_one}
    computed = {case: result for case, result, _, _ in pricing.calculate(
        dict(frame, rows=batch_one), subset, power_cap_w=750, cus=304)}
    defaults, matched, transfers = Counter(), Counter(), Counter()
    for row in frame['rows']:
        case = row['id']
        if case not in computed:
            require(group == 'A' and row['cell']['batch'] > 1 and row['ga'] == 3, 'unpriced static singleton')
            defaults['out_of_scope_batch'] += 1
        else:
            current = computed[case]
            method = current['default']
            require(method is not None, 'missing in-domain P1 default')
            defaults[method] += 1
            if method not in expected[case]:
                require(method == 'Fp8' and group in ('L3', 'L5', 'L9'), 'unregistered default')
                transfers[method] += 1
            else:
                require(current['predicted_delta'] == expected[case][method], 'P1 delta mismatch')
        for document in documents.values():
            if case not in document['rows']:
                continue
            old = document['rows'][case]
            require(old['packets_sha256'] == sha(compact(packets[case])), 'pair drift')
            for index, method in enumerate(document['methods']):
                use_legacy = method == 'PA' or case not in computed
                source = legacy[case] if use_legacy else computed[case]
                slot = methods.index(method) if use_legacy else method
                deltas = source['delta_pct']['gsu_strict']['edit'] if use_legacy else source['delta_pct']
                require(deltas[slot] == expected[case][method], f'{case} {method}: delta drift')
                if method == 'zero':
                    continue
                for arm in 'ST':
                    actual = source['cycles'][arm][slot]
                    require(actual == old['cycles'][arm][index], f'{case} {arm} {method}: endpoint drift')
                matched[method] += 1
    proof.update(matched=matched, defaults=defaults, new_unregistered_transfers=transfers,
                 p1_sha256=sha(compact(computed)), projection_sha256=sha(compact(expected)))
    return proof


def retired():
    terminal = parse(artifact('L12', 'terminal.json'))
    registry.withdrawal('L12', sha(artifact('L12', 'plan.json')))
    require(terminal['registered'] == 84 and terminal['timed_slots'] == 0, 'changed L12 disposition')
    return dict(count=0, retired=terminal['registered'], reason='pre-timing refusal',
                terminal_sha256=sha(artifact('L12', 'terminal.json')))


def check(group):
    if group == 'L12':
        return retired()
    if group in ('W', 'GF', 'L15'):
        module = 'w_replay' if group == 'W' else 'product_replay'
        return parse(subprocess.check_output(['tools/model12/cpu.sh', module, group], cwd=ROOT))
    return static(group)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument('--write', action='store_true')
    options.add_argument('--panel', choices=[*PANELS, 'L12'])
    args = parser.parse_args()
    contract = parse(verified('graph/edits/codex-model12-p1.json', FREEZE))
    for path, digest in contract['evidence']['builder_sha256'].items():
        require(sha(verified(path, FREEZE)) == digest, 'changed P1 price')
    reports = {}
    for group in ([args.panel] if args.panel else [*PANELS, 'L12']):
        proof = reports[group] = check(group)
        print(group, proof['count'], 'exact' if group != 'L12' else 'retired', proof.get('defaults', ''), flush=True)
    if not args.panel:
        require(sum(item['count'] for item in reports.values()) == 13270 + 229 + 96, 'incomplete regression')
        record = dict(contract, schema='model12/replay/1', freeze=FREEZE, evidence=reports,
                      measured_delta='No new measurement; legacy graph/edits/codex-eval11-*.json only.',
                      limits='Exact endpoint and projection replay, not accuracy. New Fp8 transfers have no old Fp8 price.')
        publish(RECORD, encode(record), args.write)


if __name__ == '__main__':
    main()
