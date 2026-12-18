"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval10/test_library.py"""

from collections import Counter

import pytest

from eval10 import census, gate, library, panel, release, strata
from graph_origami.evidence import parse, sha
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
