"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/tcov11/test_panels.py."""

import pytest

from graph_origami.evidence import ROOT, parse, sha
from perfwave9.panel import compact
from tcov11 import admit, census, forecast, mixed, wire


@pytest.mark.parametrize('group,tag,contrast', [('L11', 'x4ta', {'GA3': ['Fp8', 'zero']}),
                                                ('L12', 'x4ea', {'GA2': ['F2+GA3', 'F0']}),
                                                ('L13', 'x4ma', {'GA2': ['F2+GA3', 'F0']}),
                                                ('L14', 'x4pa', {'GA3': ['Fp', 'zero']})])
def test_price_vector_and_binding_on_exposed_rows(group, tag, contrast):
    frame = parse((census.OUT / (tag + '-plan.json')).read_bytes())
    raw = (census.OUT / (tag + '-packets.tsv')).read_text()
    api = wire if group == 'L11' else mixed
    arms = api.bind(frame, raw)
    binding = sha(compact({case: sha(compact(packets)) for case, packets in arms.items()}))
    graph = parse((ROOT / 'graph/edits' / ('codex-tcov11-' + tag + '.json')).read_bytes())
    methods, rows = graph['methods'], graph['predicted_delta']
    assert admit.primary(group) == dict(draws=10000, seed=11000 + int(group[1:]), **contrast)
    assert admit.PANELS[group][:2] == (api.extension(frame), api.abi(frame))
    forecast.validate(frame, rows, binding, methods)
    with pytest.raises(ValueError, match='ST pair'):
        forecast.validate(frame, rows, 'unexpected', methods)
    first = next(iter(rows.values()))
    first['delta_pct']['gsu_strict']['edit'][0] += 0.5
    with pytest.raises(ValueError, match='price ratio'):
        forecast.validate(frame, rows, binding, methods)


def test_public_exclusions_are_not_a_dispatch_override():
    from tcov11 import boundaries, serial

    frame = parse((census.OUT / 'x4ma-plan.json').read_bytes())
    row = frame['rows'][0]
    small = dict(frame['kernels'][row['uid']], threads=64)
    shape = tuple(row['cell'][field] for field in ('M', 'N', 'batch', 'K'))
    assert serial.guard(small, {}) == 'matrix_or_workgroup'
    assert boundaries.diagnostic(small, shape, dict(problem=set(), macro=set())) == 'workgroup_only'
    assert boundaries.diagnostic(small, shape, dict(problem={row['problem']})) == 'exposed_problem'
    assert serial.guard(small, {}) == 'matrix_or_workgroup'


@pytest.mark.parametrize('tag', ['x4ma', 'x4ea', 'x4pa'])
def test_source_cell_includes_the_serialized_b_type_even_with_short_band(tag):
    from tcov11 import dense

    frame = parse((census.OUT / (tag + '-plan.json')).read_bytes())
    row = frame['rows'][0]
    kernel = frame['kernels'][row['uid']]
    shape = tuple(row['cell'][key] for key in ('M', 'N', 'batch', 'K'))
    row['macro_class'] = dense.source_macro(shape, kernel)
    row['stratum'] = row['macro_class'] + '/' + row['size_class']
    admit.check_stratum(row, shape, kernel)
    row['band'] = '/'.join((kernel['dtype'], kernel['dtypeB'], row['out'], row['layout']))
    admit.check_stratum(row, shape, kernel)
    with pytest.raises(ValueError, match='source stratum'):
        admit.check_stratum(dict(row, band='unrelated'), shape, kernel)
    with pytest.raises(ValueError, match='source stratum'):
        admit.check_stratum(dict(row, stratum='wrong'), shape, kernel)


def test_no_admission_for_withdrawn_panel():
    with pytest.raises(ValueError, match='L12 withdrawn'):
        admit.registration('unused', 'L12', 'unused')


def test_plain_primary_counts_independent_ga3_bodies_only():
    rows = [dict(ga=3, code=number) for number in range(19)]
    assert admit.descriptive('L14', [*rows, rows[0], dict(ga=2, code=19)])
    assert not admit.descriptive('L14', [*rows, dict(ga=3, code=19)])
    assert not admit.descriptive('L13', [dict(ga=2, code=0)])


def test_selector_checks_identity_and_both_endpoints():
    from tcov11 import preflight

    row = dict(id='case', index=153, natural=1, parts=2)
    frame = dict(rows=[row])
    first = b'case S 153 153 1 1 1 1 1\n'
    second = b'case T 153 153 1 1 1 1 2\n'
    positive = first + second
    assert preflight.check(frame, positive)['endpoints'] == 2
    for invalid in (first, first + first, positive + second, positive.replace(b'153 153', b'153 143'),
                    positive.replace(b'1 1 1 1 2', b'1 1 0 1 2'), positive.replace(b'1 1 1 1 2', b'1 1 1 1 1')):
        with pytest.raises(ValueError):
            preflight.check(frame, invalid)
    with pytest.raises(ValueError, match='duplicate'):
        preflight.check(dict(rows=[row, row]), positive)
    refused = positive.replace(b'153 153 1 1 1 1', b'153 -1 1 0 0 0')
    with pytest.raises(ValueError, match='veto'):
        preflight.check(frame, refused)
    assert preflight.check(frame, refused, ['case'])['refused'] == ['case']
    with pytest.raises(ValueError, match='missed E75'):
        preflight.check(frame, positive, ['case'])


def test_coverage_does_not_impute_withdrawn_timings_or_drop_zero_key_cells():
    from tcov11 import reconcile

    item = dict(keys=5, solutions=3, initial_legal=0, extension='x4e', scheduled=4, proofs=1,
                withdrawn=2, predicate_refused=1, illegal_registered=1, timed=0)
    reconcile.screened(item, 'L12', dict(eligible=3, bound_size_multiple=1, exposed=1))
    totals = reconcile.counts([item])
    assert totals['registered'] == totals['withdrawn'] == 2
    assert totals['timed'] == totals['timed_files'] == 0
    assert totals['eligible'] == 3 and totals['illegal_registered'] == 1
    with pytest.raises(ValueError, match='incomplete key screen'):
        reconcile.screened(item, 'L12', dict(eligible=4))
    with pytest.raises(ValueError, match='incomplete key screen'):
        reconcile.screened(item, 'L12', dict(eligible=-1, exposed=6))
    reconcile.screened(item, 'L12', dict(exposed=5))
    assert item['eligible'] == 0


def test_joint_registration_overlap_even_if_link_extent_changes():
    from collections import defaultdict
    from tcov11 import reconcile

    seen = defaultdict(set)
    rows = parse((census.OUT / 'x4pa-plan.json').read_bytes())['rows']
    reconcile.include(rows[0], seen)
    with pytest.raises(ValueError, match='overlap: code'):
        reconcile.include(dict(rows[1], code=rows[0]['code']), seen)
