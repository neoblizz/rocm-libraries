"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval10/test_library.py"""

from collections import Counter
from datetime import timedelta
from types import SimpleNamespace

import pytest

from eval10 import census, gate, library, panel, release, report, score, strata, timed
from graph_origami.evidence import parse, sha
from perfwave9 import worker
from perfwave9.inventory import dense_equality


def test_dense_equality_keys_require_all_four_documented_strides():
    dense = b'- - [1125, 512, 1, 2048, 2048, 512, 1125, 1125]'
    assert dense_equality(dense, True, True) == b'- - [1125, 512, 1, 2048]'
    with pytest.raises(ValueError, match='non-dense'):
        dense_equality(dense, False, True)
    with pytest.raises(ValueError, match='non-dense'):
        dense_equality(dense.replace(b'512, 1125', b'513, 1125'), True, True)


def test_census_covers_all_sources_and_preserves_unresolved_keys():
    record = parse(census.OUTPUT.read_bytes())
    files = record['files']
    assert len(files) == record['file_count'] == 859
    assert record['families']['gfx942'] == 679
    assert record['reasons'] == Counter(item['reason'] for item in files.values())
    assert record['reasons']['different_cu_count'] == 180
    assert record['reasons']['check_serialized_release'] == 30
    counts = Counter()
    for path, item in files.items():
        assert (item['reason'] == 'different_cu_count') == (not path.startswith('gfx942/'))
        if 'keys' not in item:
            continue
        assert sum(item['strata'].values()) == item['keys']
        assert item['strata'].keys() == item['first_exact'].keys()
        counts.update(item['strata'])
        for cell, example in item['first_exact'].items():
            if 'index' in cell:
                assert example['uid'] is None and example['tile'] is None
            else:
                assert census.macro_class(*example['tile'][:2]) == cell.split('/')[0]
    assert sum(counts.values()) == record['exact_keys'] == 35595928
    assert sum(count for cell, count in counts.items() if cell.startswith('ambiguous-index/')) == 4


def test_library_screen_accounts_for_all_keys_in_every_compatible_source_file():
    raw = census.OUTPUT.read_bytes()
    population = {name: item for name, item in parse(raw)['files'].items() if item['reason'] == 'check_serialized_release'}
    screen = parse(library.SCREEN.read_bytes())
    plan = parse(library.REGISTRATION.read_bytes())
    assert sha(raw) == plan['census_sha256'] == screen['census_sha256']
    assert plan['screen_sha256'] == sha(library.SCREEN.read_bytes())
    assert screen['files'].keys() == population.keys()
    selected = Counter((row['logic_file'], row['stratum']) for row in plan['rows'])
    totals = Counter()
    for path, info in screen['files'].items():
        assert population[path]['strata'] == {cell: sum(count.values()) for cell, count in info['by_stratum'].items()}
        for cell, counts in info['by_stratum'].items():
            assert counts.keys() == info['first_example'][cell].keys()
            assert selected[path, cell] == info['selected'][cell] <= counts.get('eligible', 0)
            totals.update(counts)
    assert screen['reasons'] == totals and sum(totals.values()) == 6130048
    assert len(selected) == screen['selected_cells'] == 367
    assert len({path for path, _ in selected}) == screen['selected_files'] == 26


def test_l_is_disjoint_through_g_and_bound_to_packed_arms():
    plan = panel.plan('L')
    rows = plan['rows']
    previous = [row for group in 'EFG' for row in panel.plan(group)['rows']]
    for field in (*strata.IDENTITY, 'id'):
        values = {strata.token(row, field) for row in rows}
        assert len(values) == 1000 and values.isdisjoint(strata.token(row, field) for row in previous)
    assert Counter(map(panel.category, rows)) == {'GA2/g1': 57, 'GA3/g1': 650, 'GA3/g>1': 293}
    assert len(panel.replicas(rows, 'L')) == 101
    assert panel.replicas(rows, 'L') == panel.replicas(rows[::-1], 'L')
    packets = (panel.OUT / 'l-packets.tsv').read_text()
    assert len(packets.splitlines()) == 2057
    bound = panel.bind(plan, packets, resolve=panel.strict)
    jobs = gate.read(gate.files('L')[0])
    assert gate.digest(gate.files('L')[0]) == gate.PANELS['L'][0]
    assert jobs['replicate'] == panel.replicas(rows, 'L') and jobs['registration'] == panel.L_PIN
    assert jobs['plan_sha256'] == panel.L_PLAN and jobs['build']['probe_inputs']
    assert sha(panel.pack_input(plan)) == jobs['build']['input_sha256']
    assert sha(packets.encode()) == jobs['build']['packets_sha256']
    assert jobs['build']['releases'].keys() == library.RELEASES.keys()
    for row in rows:
        job = jobs['jobs'][row['id']]
        assert job['command'] == panel.command(row, bound[row['id']], ['ST'], strided=True)
        assert row['parts'] == (2 if row['natural'] == 1 else 1)
        assert row['logic_file'].startswith('gfx942/Equality/' if row['release'] == 'EqBias' else 'gfx942/GridBased/')
        assert sum(len(item['launches']) for item in bound[row['id']].values()) == 2 + (row['ga'] == 2)


def test_native_post_support_uses_serialized_groups_including_two_element_vectors():
    frame = panel.plan('L')
    packets = (panel.OUT / 'l-packets.tsv').read_text()
    reasons = release.fallback_reasons(frame, packets)
    assert release.stock_refusals(frame) == []
    assert Counter(reasons.values()) == {'outside_profile': 4, 'different_helper': 8}
    assert release.native_fallback(frame, packets) == sorted(reasons)
    cases = {row['id'] for row in frame['rows'] if row['ga'] == 2 and row['cell']['M'] % 4 == 2
             and row['cell']['M'] * row['cell']['N'] > 2048}
    assert len(cases) == 4 and all(reasons[case] == 'different_helper' for case in cases)
    record = next(line for line in packets.splitlines() if line.split()[0] in cases and line.split()[4] == '1')
    fields = record.split()
    fields[6] = str(int(fields[6]) * 2)
    with pytest.raises(ValueError, match='PostGSU geometry'):
        release.fallback_reasons(frame, packets.replace(record, ' '.join(fields)))


def test_l_marginals_include_empty_cells_but_cannot_authorize_a_pooled_gain():
    prices = dict.fromkeys(score.METHODS['L'], 0)
    prices['Fp'] = -4
    rows = [dict(case=str(index), resolved=True, between_pp=1, floor_pp=1, observed=-4, predicted_pct=prices,
                 dtype='f16', input_output='f16/f32', layout='NN', macro_class='small',
                 size_class='medium/shortK' if index else 'small/shortK') for index in range(20)]
    groups = score.library_strata(rows)
    assert len(groups['size_class']) == 9
    assert groups['size_class']['small/longK']['primary_contrast']['upper_below_zero'] is None
    for levels in groups.values():
        assert sum(group['n'] for group in levels.values()) == len(rows)
        for group in levels.values():
            test = group['primary_contrast']
            assert test['seed'] == 10034 and test['contrast'] == 'Fp minus F0'
            assert not group['methods']['Fp']['s94']['held_out_cell']
            if group['n']:
                assert test['draws'] == 10000 and test['upper_below_zero']
    assert score.audit_method(rows, 'Fp', True)['s94']['passed']
    assert not groups['dtype']['f16']['methods']['Fp']['s94']['passed']
    with pytest.raises(ValueError, match='unreported library stratum'):
        score.library_strata([dict(rows[0], size_class='invalid')])


def test_l_full_plan_fixes_all_cells_and_refill_opportunities_before_costs():
    frame = panel.plan('L')
    assert score.METHODS['L'] == score.METHODS['G'] and score.PRIMARY['L'] == ('Fp', 10034)
    assert list(score.L_CELLS.values()) == [57, 0, 650, 293]
    assert Counter(map(panel.category, frame['rows'])) == +Counter(score.L_CELLS)
    support = Counter()
    for row in frame['rows']:
        capacity = 304 * frame['kernels'][row['uid']]['recipe']['size']['CUOccupancy']
        before, after = [(row['tiles'] * parts + capacity - 1) // capacity for parts in (row['natural'], row['parts'])]
        if before != after:
            assert after > before and row['parts'] == 2
            support[panel.category(row)] += 1
    assert support == {'GA2/g1': 37, 'GA3/g1': 437}


def test_price_coverage_never_hides_an_unpriced_launch_or_drops_a_fallback():
    frame = panel.plan('L')
    packets = (panel.OUT / 'l-packets.tsv').read_text()
    fallbacks = release.fallback_reasons(frame, packets)
    missing = next(row for row in frame['rows'] if row['ga'] == 3)
    priced = {row['id'] for row in frame['rows']} - {missing['id']}
    for unpriced in ({}, {missing['id']: ''}, {missing['id']: 'reason', next(iter(priced)): 'duplicate'}):
        with pytest.raises(ValueError, match='pricing disposition'):
            panel.price_coverage(frame, 'test', priced, fallbacks, unpriced)
    record = panel.price_coverage(frame, 'test', priced, fallbacks, {missing['id']: 'unsupported'})
    assert record['summary']['unpriced_reasons'] == {'unsupported': 1}
    assert record['summary']['priced'] == 999 and record['summary']['sampled_files'] == 26
    assert record['plan_sha256'] == panel.L_PLAN
    item = record['rows'][missing['id']]
    assert not item['priced'] and item['logic_file'] == missing['logic_file']
    assert item['stratum'] == missing['band'] + '/' + missing['stratum']
    assert all(record['rows'][case]['priced'] for case in fallbacks)


def test_l_origin_deadline_is_inclusive_and_completion_is_strict_on_the_upper_clock_bound():
    assert timed.forecasts('L').keys() == {'L'}
    latest = timed.L_FORECAST
    peer = dict(pushed=latest.isoformat(), verified_at=(latest + timedelta(seconds=1)).isoformat())
    receipt = dict(peer=peer, e_scored=None)
    published = (latest + timedelta(minutes=1)).isoformat()
    publication = dict(committed=published, pushed=published, verified_at=published, branch=timed.OWN)
    timed.ordering('L', receipt, publication)
    with pytest.raises(ValueError, match='late L forecast'):
        timed.ordering('L', dict(receipt, peer=dict(peer, pushed=peer['verified_at'])), publication)
    start = latest.timestamp() + 100
    bracket = [start, start - 53, start + 1]
    assert timed.clock_bounds(bracket) == (53, 54)
    assert timed.completion(bracket, (timed.CUTOFF - timedelta(seconds=55)).isoformat())
    with pytest.raises(ValueError, match='exceeds cutoff'):
        timed.completion(bracket, (timed.CUTOFF - timedelta(seconds=54)).isoformat())
    with pytest.raises(ValueError, match='clock outside'):
        timed.clock_bounds([start, start - 119, start + 1])
    with pytest.raises(ValueError, match='session margin'):
        timed.launch_window(timed.CUTOFF.timestamp() - 900)


def test_expired_batch_cannot_start_a_timed_probe(monkeypatch):
    monkeypatch.setattr(worker.subprocess, 'run', lambda *args, **kwargs: pytest.fail('late launch'))
    monkeypatch.setattr(worker.time, 'time', lambda: 10)
    args = SimpleNamespace(timed=True, batch_deadline=10, lane='l')
    with pytest.raises(ValueError, match='batch cutoff'):
        worker.batch(args, {}, 'probe', {'case': {'command': 'test'}}, 0, 'release', ['case'], 0)


def test_l_frozen_compositions_include_the_fixed_prices_alongside_mover_sensitivity():
    fixed = dict(natural=2, observed=5, predicted_pct={'F2': 2, 'F2+GA3': 2, 'Fp': 1, 'Fp+M': 1})
    moved = dict(natural=1, observed=4, predicted_pct={'F2': 2, 'F2+GA3': 4, 'Fp': 4, 'Fp+M': 6})
    result = score.library_refills([fixed, moved])
    assert result['key_secondary']['n'] == result['composition_secondary']['n'] == 2
    assert result['key_secondary']['seed'] == result['composition_secondary']['seed'] == 10034
    assert result['restricted']['changed'] == 1
    assert result['restricted']['refill']['upper_below_zero']
    assert not result['restricted']['composition']['upper_below_zero']
    unchanged = score.library_refills([fixed])
    assert unchanged['key_secondary']['upper_below_zero'] is None
    assert unchanged['composition_secondary']['status'] == 'M not exercised (0 by construction)'
    assert score.library_refills([])['key_secondary']['status'] == 'no observations'


@pytest.mark.parametrize('group,count,files,fallbacks,pressure_counts,refill_counts', [
    ('L', 1000, 26, {'different_helper': 8, 'outside_profile': 4},
     {'GA2/g1': 11, 'GA3/g1': 213, 'GA3/g>1': 179}, {'GA2/g1': 37, 'GA3/g1': 437}),
    ('L2', 2000, 24, {'outside_profile': 2},
     {'GA2/g1': 2, 'GA3/g1': 664, 'GA3/g>1': 150}, {'GA2/g1': 3, 'GA3/g1': 1308})])
def test_public_l_coverage_binds_all_quotes_and_native_service_reasons(
        group, count, files, fallbacks, pressure_counts, refill_counts):
    frame = panel.plan(group)
    receipt = gate.read(timed.path(group, 'release.json'))
    summary = report.coverage(frame, receipt, timed.ARCHIVED[group])
    assert summary['priced'] == summary['sampled'] == count and not summary['unpriced']
    assert summary['priced_files'] == summary['sampled_files'] == files
    assert summary['native_fallback'] == fallbacks
    assert set(receipt['native_fallback']) == receipt['fallback_reasons'].keys()
    pressure, refill = Counter(), Counter()
    for row in frame['rows']:
        case = row['id']
        values = dict(zip(receipt['methods'], receipt['rows'][case], strict=True))
        assert values['zero'] == values['stock'] == 0
        if case in receipt['native_fallback']:
            assert values['F0'] == values['F1'] and values['Fp'] == values['F2']
        if values['Fp'] != values['F0']:
            pressure[panel.category(row)] += 1
        if values['Fp+M'] != values['Fp']:
            refill[panel.category(row)] += 1
    assert pressure == pressure_counts
    assert refill == receipt['changed'] == refill_counts
    receipt['fallback_reasons'].popitem()
    with pytest.raises(ValueError, match='coverage drift'):
        report.coverage(frame, receipt, timed.ARCHIVED[group])
