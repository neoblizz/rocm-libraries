"""Usage: git fetch origin; tools/cover11/cpu.sh python3 -B -m cov12b.handoff [--preview|--write]. CPU only."""

import argparse
from collections import Counter

from cov12b import aux_control, aux_link, census, checks, directory, odd_service, outputs, route, side
from eval10 import strata
from eval12 import history
from graph_origami.evidence import parse, require, sha, verified
from perfwave9.panel import compact, save
from sk11 import fresh


B9 = 'fd92a5cf1a6f3466b39964817fe6f10c4769e31e'
OUT = census.OUT / 'phase13.json'
CHANGES = {
    'fp8_amax': 'No harness-only fix. A split-capable incumbent must first support a deterministic cross-part max. '
                'Then bind, prove and price partial and final amaxD in both arms.',
    'auxiliary_E': 'Reauthorize and live-gate the two withdrawn B8 rows. For more, use new disjoint native keys. '
                   'Reuse B7 for its own Half carrier; otherwise prove the actual D/E '
                   'formats and independently price the writer at the original width.',
    'fp8_E': 'Reauthorize and live-gate the withdrawn Half E row. For FNUZ E use a new disjoint control and target. '
             'Bind the actual E storage, quantize the reference and '
             'measure a separate one-byte preactivation writer. B8 wrote Half E.',
    'X3_additional_output': 'Prove the Float 32x32x2x1 path and new disjoint problems per interface. E and B need a '
                            'separately authorized large logical budget or smaller keys. D needs the reduction carrier.',
    'fp8_gradient_B': 'One-wave P1 service and support proof, odd FNUZ reference, Float D and typed column gradient, '
                      'priced scaled reduction and a second depth-eligible problem per operand ordering.',
    'gradient_A': 'Fresh one-block problems. Implement row bias output and M-partials with A-specific fold and price. '
                  'Four-block requires a block-aware backend before any such offer.',
    'gradient_B': 'Reauthorize and live-gate the withdrawn NN row. For new disjoint one-block problems, '
                  'extend the B9 exact roster only after reproof. Float D singletons '
                  'also need a one-wave ABI, typed sum and price.',
    'gradient_D': 'New disjoint problems. Bind input E, derivative, transient workspace and separate bias reduction, '
                  'verify D and bias, price the complete two- versus three-launch sequences.',
}


def offers():
    pins = {'auxiliary_E': aux_link.B8, 'fp8_E': aux_link.B8, 'gradient_B-odd': B9}
    rows, receipts = {}, {}
    for name, pin in pins.items():
        raw = verified(census.OUT / f'supply-{name}.json', pin)
        edit = checks.EDIT / f'codex-cov12b-{name}.json'
        require(sha(raw) == aux_control.seal(edit, pin)['sha256'], 'different offer')
        document = parse(raw)
        receipts[name] = dict(pin=pin, supply=sha(raw), edit=sha(verified(edit, pin)))
        for row in document['rows']:
            path = row['logic_file']
            require(path not in rows and document['files'][path]['fresh'] == [row['id']], 'repeated offered path')
            rows[path] = (row, 'B9e' if pin == B9 else 'B8')
    require(len(rows) == 4 and len({row['problem'] for row, stage in rows.values()}) == 4, 'not four offers')
    receipts['e_link'] = sha(verified(aux_link.EDIT, B9))
    return rows, receipts


def classify(family, release, keys):
    if family == 'fp8_amax':
        require(all(item['b4'] == 'AmaxDCheck_requires_GSU1' for item in keys), 'amax split guard changed')
        return 'amax_requires_GSU1'
    original = [item for item in keys if not item['b4_hits']]
    if not original:
        return 'already_closed_at_B4'
    if family == directory.X3:
        item, = original
        require(not item['hits'] and item['instruction'] == [32, 32, 2, 1], 'different X3 residual')
        if release == 'SideFloatD':
            require(item['key'] == [128, 128, 1, 1280], 'different Float derivative')
            return 'one_Float_D_problem'
        require(release in ('SideFloatE', 'SideFloatB') and item['logical_D'] == 173834240 > strata.SPACE,
                'different Float allocation')
        return release + '_logical_cap'
    if all(item['key'] == [1, 1, 1, 128] for item in original):
        require(all('problem' in item['hits'] for item in original), 'singleton problem not excluded')
        return 'singleton_matches_B6'
    if family == 'fp8_gradient_B':
        require(len(original) == 2 and all(item['threads'] == 64 and not item['hits'] for item in original),
                'different single-wave roster')
        short, odd = sorted(original, key=lambda item: item['key'][-1])
        require(short['key'][-1] == short['du'] == 64 and odd['key'][-1] in (77, 777)
                and odd['key'][-1] >= 2 * odd['du'], 'different K eligibility')
        return 'one_wave_only_one_deep_key'
    require(all('problem' in item['hits'] for item in original), 'unexplained fresh output')
    if release in (side.HALF, side.REDUCE):
        require({tuple(item['key']) for item in original} == {(128, 128, 1, 320), (4607, 1335, 1, 320),
                                                             (4608, 1408, 1, 320)}, 'different E roster')
        return 'shared_B6_B8_problems'
    require(family in ('gradient_A', 'gradient_B') and all(item['key'][:3] == [512, 256, 1] and
            item['key'][-1] in (511, 1023) for item in original), 'different gradient roster')
    return 'shared_B9_problems'


def account(files):
    result = {}
    for family in census.OUTPUTS:
        group = [item for item in files.values() if item['family'] == family]
        stages = Counter(item['offer'] for item in group)
        blockers = Counter(item['blocker'] for item in group if not item['offer'])
        require(sum(blockers.values()) == stages[None], 'wrong blocker accounting')
        result[family] = dict(files=len(group), keys=sum(len(item['keys']) for item in group), B8=stages['B8'],
                              net_B8=len(group) - stages['B8'], B9e=stages['B9e'], remaining=stages[None],
                              blockers=blockers, minimum_change=CHANGES[family])
    totals = {field: sum(item[field] for item in result.values())
              for field in ('files', 'keys', 'B8', 'net_B8', 'B9e', 'remaining')}
    require(totals == dict(files=98, keys=549, B8=3, net_B8=95, B9e=1, remaining=94), 'different S42 cut')
    return result, totals


def report(revisions):
    old = aux_control.screen()
    offered, receipts = offers()
    blocked, entries, closure = route.closure(revisions)
    registered = {axis: set(values) for axis, values in blocked.items()}
    closure['with_prior'] = odd_service.reserve(blocked, entries)
    fresh.include(blocked, [row for row, stage in offered.values() if stage == 'B9e'])
    fresh.close(blocked, entries)
    closure['with_all_offers'] = history.digest({field: blocked[field] for field in fresh.packets.KEYS})
    source = {path: data for path, data in directory.population().items() if data['tranche'] in census.OUTPUTS}
    require(source.keys() == old['files'].keys(), 'different S42 paths')
    files = {}
    for path, table in directory.read(source).items():
        outputs.check_contract(table)
        prior = old['files'][path]
        require(prior['header'] == table.header, 'changed native table')
        family, release = prior['tranche'], table.header['release']
        keys = []
        for (shape, index, issue), previous in zip(table.choices, prior['decisions'], strict=True):
            current, _ = checks.inspect(table, shape, index, issue, blocked)
            require(list(shape) == previous['key'] and index == previous['index'] and current['uid'] == previous['uid']
                    and set(previous['hits']) <= set(current['hits']), 'changed source key or missing exclusion')
            keys.append(dict(key=list(shape), index=index, uid=current['uid'], b4=previous['reason'],
                             registered_hits=checks.exposure(table.items[index], shape, registered),
                             b4_hits=previous['hits'], hits=current['hits'], source_issue=issue, physical=current['physical'],
                             logical_D=previous['minimum_split_bytes'], du=current['depth_u'], threads=current['threads'],
                             instruction=current['instruction']))
        row, stage = offered.get(path, (None, None))
        files[path] = dict(family=family, release=release, digit=prior['digit'], keys=keys, interface=prior['interface'],
                           disposition='offered_withdrawn_unrun' if row else 'not_offered',
                           offer=stage, case=row['id'] if row else None, blocker=None if row else classify(family, release, keys))
    families, totals = account(files)
    inputs = dict(offers=receipts, b4=aux_control.SCREEN, screen=sha(verified(outputs.OUT, aux_control.SCREEN)),
                  directory=directory.BASE, modules={name: sha((checks.TOOLS / name).read_bytes()) for name in
                  ('handoff.py', 'checks.py', 'directory.py', 'outputs.py', 'route.py', 'odd_service.py')})
    return dict(schema='cov12b/phase13/1', registration=False, inputs=inputs, closure=closure, families=families,
                files=files, counts=totals, withdrawal=dict(P17=3, P19=1, P20_outside_outputs=1, covered_by_these=0),
                scope='Registered_hits are actual exclusions. Hits additionally reserve all six historical offers for '
                      'non-overlapping file accounting only. Withdrawal is not exposure. No timing credit.')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument('--preview', action='store_true')
    mode.add_argument('--write', action='store_true')
    args = cli.parse_args()
    document = report(checks.tips() if args.write or args.preview else parse(OUT.read_bytes())['closure']['tips'])
    raw = compact(document)
    if not args.preview:
        save(OUT, raw, args.write)
    print(sha(raw), len(raw), document['counts'], document['closure']['closed'], document['closure']['with_all_offers'])
    for name, summary in document['families'].items():
        print(name, summary['keys'], summary['remaining'], dict(summary['blockers']))
