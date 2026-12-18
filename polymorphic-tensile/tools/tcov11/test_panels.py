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
