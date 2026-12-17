"""Usage: from detaxis.recovery import protected; CPU guard on a screened D2 incumbent, not dispatch."""

import re

from detaxis.axis import predict
from detaxis.packet import launch
from detaxis.register import predictions
from detaxis.registry import KINDS, candidate
from graph_core import apply_edit, check_predicates, parse_edit, requirement_ok
from graph_origami.evidence import encode, require
from graph_origami.fresh import numeric


PATTERN = 'graph-core-uso1-preserved-axis'


def check_identity(kernel, blocked):
    recipe, abi = kernel['recipe'], kernel['abi']
    require(type(recipe.get('index')) is int and recipe['index'] >= 0 and recipe.get('arch') == 'gfx942'
            and kernel.get('release') in KINDS, 'invalid release or index')
    require(str(numeric(recipe.get('uid'))) not in blocked['uid'], 'exposed UID')
    digests = (recipe.get('symbol_sha256'), abi.get('body'), abi.get('args_sha256'), kernel.get('mapping_sha256'))
    require(all(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) for value in digests),
            'invalid kernel digest')
    size = recipe['size']
    macro = '|'.join(map(str, ('gfx942', kernel['dtype'], *size['macroTile'][:2], size['depthU'])))
    selected = dict(uid=recipe['uid'], index=recipe['index'], symbol=recipe['symbol_sha256'],
                    release=kernel['release'], macro=macro)
    require(selected['symbol'] not in blocked['symbol'] and kernel['macro'] == macro
            and any(encode(alias) == encode(selected) for alias in kernel.get('aliases', [])),
            'unbound release identity')


def protected(pattern, row, kernel, off_word, blocked):
    """Return requirements worth bitwise gating, never infer the driver from layout or outcomes."""
    require(pattern['id'] == PATTERN and pattern['kind'] == 'correctness' and pattern['unpriced'] is True,
            'not the unpriced OFF rule')
    check_identity(kernel, blocked)
    cell = row['cell']
    size = kernel['recipe']['size']
    prediction = predict(cell, size, off_word)
    shape = tuple(cell[field] for field in ('M', 'N', 'batch', 'K'))
    registered = candidate(shape, kernel, blocked)
    require(isinstance(registered, dict) and encode({key: row.get(key) for key in registered}) == encode(registered),
            'not the screened D2 incumbent')
    if 'launch' in row or 'predictions' in row:
        cohort = 'column' if 'stratum' in row else 'axis'
        expected = predictions(registered, kernel, cohort)
        packet = launch(dict(registered, predictions=expected), kernel, cohort)
        require(encode(row.get('predictions')) == encode(expected) and encode(row.get('launch')) == encode(packet),
                'registered predictions or launch changed')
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
