"""Usage: from detaxis.recovery import protected; CPU guard on a screened D2 incumbent, not dispatch."""

from detaxis.axis import predict
from detaxis.registry import candidate
from graph_core import apply_edit, check_predicates, parse_edit, requirement_ok
from graph_origami.evidence import encode, require


PATTERN = 'graph-core-uso1-preserved-axis'


def protected(pattern, row, kernel, off_word, blocked):
    """Return requirements worth bitwise gating, never infer the driver from layout or outcomes."""
    require(pattern['id'] == PATTERN and pattern['kind'] == 'correctness' and pattern['unpriced'] is True,
            'not the unpriced OFF rule')
    cell = row['cell']
    size = kernel['recipe']['size']
    prediction = predict(cell, size, off_word)
    shape = tuple(cell[field] for field in ('M', 'N', 'batch', 'K'))
    registered = candidate(shape, kernel, blocked)
    require(isinstance(registered, dict) and encode({key: row[key] for key in registered}) == encode(registered),
            'not the screened D2 incumbent')
    regime = pattern['expected_recovery']['regime']
    if row['layout'] not in regime['layouts']:
        return []
    natural = dict(cell, uso=0, SU=size['staggerU'], shift=size['staggerStrideShift'],
                   mapping=size['staggerUMapping'], PGR=size['PrefetchGlobalRead'])
    require(not check_predicates(pattern['applicability'], natural), 'inapplicable OFF rule')
    strict, _, refused = apply_edit(natural, parse_edit(pattern['trigger']['edit']))
    require(not refused and strict['uso'] == 1 and requirement_ok(strict, 'both'), 'invalid strict control')
    restored, _, refused = apply_edit(strict, parse_edit(pattern['compensation']['edit']))
    require(not refused and all(restored[key] == value for key, value in natural.items()), 'not the natural launch')
    eligible = (regime['single_start'] if prediction['starts'] == 1 else
                regime['multi_start_by_mapping'][str(prediction['mapping'])])
    require(eligible == [axis for axis in pattern['requirement'] if requirement_ok(restored, axis)],
            'rule disagrees with graph closure')
    return list(eligible)
