"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12b/test_release.py"""

from collections import Counter
from copy import deepcopy

import pytest

from cov12b import aux_control as control, aux_link, aux_price, aux_supply, aux_veto, aux_wire, census, checks, oracle, side
from cov12b import odd, odd_supply
from graph_origami.evidence import ROOT, git, parse, sha
from perfwave9.panel import compact


def test_complete_frozen_cut():
    source = parse(census.INDEX.read_bytes())
    registry = parse((ROOT / 'orchestration/ledger/frozen.json').read_bytes())
    edits = list(checks.EDIT.glob('codex-cov12b-*.json'))
    original = parse(git('show', 'ee8d54c2f6ff6fa2e668780eb5556ad2f0186300:polymorphic-tensile/orchestration/ledger/frozen.json'))
    parents = {key for key in original if key.startswith('polymorphic-tensile/graph/edits/codex-cov12b-')}
    assert len(parents) == 23 and all(original[key] == registry[key] for key in parents)
    assert {path.relative_to(ROOT.parent).as_posix() for path in edits} == parents | {
        'polymorphic-tensile/graph/edits/codex-cov12b-b9-service.json',
        'polymorphic-tensile/graph/edits/codex-cov12b-b9g.json',
        'polymorphic-tensile/graph/edits/codex-cov12b-gradient_B-odd.json'}
    for path in edits:
        assert registry[path.relative_to(ROOT.parent).as_posix()]['sha256'] == sha(path.read_bytes())
    supplies = {path.stem.removeprefix('supply-'): path for path in census.OUT.glob('supply-*.json')}
    assert supplies.pop('gradient_B-odd') == odd_supply.OUT
    assert len(supplies) == 15 and supplies.keys() == source['classes'].keys()
    files, rows = set(), []
    counts = Counter()
    for name, path in supplies.items():
        document = parse(path.read_bytes())
        edit = parse((checks.EDIT / f'codex-cov12b-{name}.json').read_bytes())
        assert not document['registration'] and edit['measured_delta'] is None
        assert bool(edit['predicted_delta']) == bool(document['rows'])
        assert edit['evidence']['sha256'] == sha(path.read_bytes())
        assert checks.summary(document['files']) == document['counts'] == edit['evidence']['counts']
        assert edit['evidence']['closure'] == document['closure']['closed']
        assert not files.intersection(document['files'])
        files.update(document['files'])
        for logic, record in document['files'].items():
            original = source['files'][logic]
            assert record['digit'] == original['digit'] == sha(logic.encode())[0]
            assert record['owner'] == original['owner'] and record['tranche'] == original['tranche'] == name
            assert len(record['decisions']) == original['keys']
            assert record['reasons'] == Counter(item['reason'] for item in record['decisions'])
            assert record['fresh'] == [item['id'] for item in record['decisions'] if item['reason'] == 'fresh']
        assert {case for record in document['files'].values() for case in record['fresh']} == {
            row['id'] for row in document['rows']}
        rows.extend(document['rows'])
        counts.update({key: document['counts'][key] for key in ('keys', 'files', 'unlocked', 'pairs')})
    assert files == source['files'].keys() and counts == dict(files=145, keys=860, unlocked=5, pairs=5)
    for key in ('id', 'uid', 'symbol', 'body', 'code', 'problem', 'logic_file'):
        assert len({row[key] for row in rows}) == 5
    extension = parse(odd_supply.OUT.read_bytes())
    assert extension['files'].keys() == parse(odd_supply.PRIOR.read_bytes())['files'].keys()
    assert extension['counts'] == checks.summary(extension['files'])
    assert extension['counts']['keys'] == 24 and extension['counts']['unlocked'] == extension['counts']['pairs'] == 1
    assert extension['rows'][0]['uid'] == odd.OFFER
    rows.extend(extension['rows'])
    assert len(rows) == 6
    for key in ('id', 'uid', 'symbol', 'body', 'code', 'problem', 'logic_file'):
        assert len({row[key] for row in rows}) == 6


def test_new_odd_offer_does_not_replace_b4_or_reuse_control():
    document = parse(odd_supply.OUT.read_bytes())
    edit = parse(odd_supply.EDIT.read_bytes())
    assert edit == odd_supply.edit(document) and edit['evidence']['sha256'] == sha(odd_supply.OUT.read_bytes())
    assert not document['registration'] and edit['measured_delta'] is None
    assert edit['predicted_delta']['method'] == 'F0+B' and 'EPILOGUE' in edit['nodes'] and 'perf:EPILOGUE->TIME' in edit['edges']
    offer, = document['rows']
    assert document['proof_case'] != offer['id'] and offer['cell']['K'] == 1023 and offer['layout'] == 'NN'
    assert document['handoff']['owner_at_offer'] == 'codex-sweep12p'
    original = parse(odd_supply.PRIOR.read_bytes())
    assert original['rows'] == [] and document['inputs']['original']['refusal'] == sha(odd_supply.PRIOR.read_bytes())
    assert document['selector']['flags'] == {'11111': 2} and not any(document['closure']['joint']['hits'].values())
    assert document['proof_case'] == 'cov12b-97bd4a8561144462'
    assert document['counts']['reasons'] == dict(prior_exposure=17, public_control=1, same_problem_as_control=3,
                                                 same_problem_as_offer=2, fresh=1)
    for name, record in document['files'].items():
        assert record['fresh'] == ([offer['id']] if name == offer['logic_file'] else [])
        for updated, previous in zip(record['decisions'], original['files'][name]['decisions'], strict=True):
            assert updated['b4_reason'] == previous['reason'] and updated['key'] == previous['key']


def test_combined_pool_e_offer_and_exact_probe():
    report = control.screen()
    controls, rows = control.choose(report)
    frame = aux_wire.frame_for(report, rows)
    selector = aux_wire.d27(frame, report['preflight'])
    assert selector['flags'] == {'11111': 6}
    raw, receipt, jobs = oracle.serialize(frame, report['preflight'])
    packets = side.bind(frame, raw.decode('ascii'))
    assert set(packets) == set(control.OFFERS) and not set(control.CONTROLS).intersection(packets)
    for name, release in aux_supply.CLASSES.items():
        document = parse((census.OUT / f'supply-{name}.json').read_bytes())
        assert document['rows'] == [row for row in rows if row['release'] == release]
        assert document['proof_case'] == next(row['id'] for row in controls if row['release'] == release)
        assert document['inputs']['rates'] == aux_price.DIGEST
        assert document['closure']['joint_both']['components'] == 3
        assert not any(document['closure']['joint_both']['hits'].values())
        assert receipt['probe'] == document['build']['probe'] == parse(oracle.JOBS.read_bytes())['build']['probe']
        for row in document['rows']:
            case = row['id']
            assert jobs[case]['packets_sha256'] == sha(compact(packets[case])) == document['packet_hashes'][case]
            kernel = frame['kernels'][row['uid']]
            assert aux_supply.interface(row, packets[case], kernel) == document['interface']
            tampered = deepcopy(packets[case])
            tampered['S']['launches'][0]['width'] = 128
            with pytest.raises(ValueError, match='workgroup'):
                aux_supply.interface(row, tampered, kernel)
            changed = deepcopy(packets[case]['T']['launches'][1])
            changed['symbol'] = '0' * 64
            with pytest.raises(ValueError, match='one serialized helper'):
                aux_supply.helper_schema(release, changed)


def test_gate_retains_all_original_checksums():
    gate = parse(oracle.GATE.read_bytes())
    veto = parse(aux_veto.OUT.read_bytes())
    oracle.verify_checks(gate, veto)
    gate['rows'][control.CONTROLS[0]]['gates']['S'][2][1] ^= 1
    with pytest.raises(ValueError, match='sample digest'):
        oracle.verify_checks(gate, veto)


def test_addendum_references_only_frozen_e_offers():
    link = aux_link.addendum()
    assert link == parse(aux_link.EDIT.read_bytes()) and not link['additional_files']
    assert 'EPILOGUE' in link['nodes'] and 'perf:EPILOGUE->TIME' in link['edges']
    offers = link['evidence']['offers']
    assert set(offers) == set(control.OFFERS) and {row['owner_at_B8'] for row in offers.values()} == {'codex-sweep12p'}
    assert {row['digit'] for row in offers.values() if row['original_owner'] == 'codex-sweep12s'} == {'a'}
