"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_local_history.py"""

from collections import defaultdict

import pytest

from eval11 import g1, gf, local_history as history


def example(number):
    return dict(index=number, uid=str(number), symbol=f'sym{number}', body=f'padded{number}', code=f'text{number}')


def row(number):
    return dict(example(number), uid=f'0u{number}', M=32, N=32 * number, K=128)


@pytest.mark.parametrize('field', history.AXES)
def test_every_workstation_identity_blocks_registration(field):
    directory = {1: example(1)}
    blocked = defaultdict(set)
    case = row(1)
    assert not any(history.check([case], directory, blocked).values())
    blocked[field].add(history.identity(case, directory)[field])
    with pytest.raises(ValueError, match='exposure'):
        history.check([case], directory, blocked)


def test_workstation_alias_and_problem_even_on_different_types():
    directory = {number: example(number) for number in range(1, 4)}
    directory[1]['symbol'] = directory[2]['symbol']
    directory[2]['code'] = directory[3]['code']
    blocked = defaultdict(set, index={1})
    history.prior.expand(blocked, directory)
    with pytest.raises(ValueError, match='exposure'):
        history.check([row(3)], directory, blocked)
    directory = {number: example(number) for number in range(1, 3)}
    with pytest.raises(ValueError, match='duplicate'):
        history.check([dict(row(1), dtype='f16'), dict(row(2), N=32, dtype='bf16')], directory, defaultdict(set))


def test_shape_is_mnk_batch_and_must_be_bound_to_release():
    assert history.problem({'cell': dict(M=8, N=4, K=64, batch=2)}) == 'gfx1201|8|4|64|2'
    with pytest.raises(ValueError, match='problem'):
        history.identity(dict(row(1), problem='gfx1201|32|32|129|1'), {1: example(1)})
    with pytest.raises(ValueError, match='release'):
        history.identity(dict(row(1), uid='0u2'), {1: example(1)})


def test_gf_matching_avoids_pilot_and_reuses_neither_text_nor_shape():
    directory = {number: example(number) for number in range(1, 5)}
    blocked = defaultdict(set, index={4})
    history.prior.expand(blocked, directory)
    options = []
    for rank, (index, width) in enumerate([(1, 1), (1, 2), (2, 1), (3, 3), (4, 4)]):
        item = dict(row(index), N=width, id=f'gf11-{rank:016x}', stratum='add', file='table')
        options.append(dict(item, problem=history.problem(item)))
    selected, stats = gf.match(options, directory, blocked)
    assert stats['matched'] == 3 and stats['eligible'] == 4
    assert [item['N'] for item in selected] == [2, 1, 3]
    assert [item['index'] for item in selected] == [1, 2, 3]
    assert gf.match(list(reversed(options)), directory, blocked) == (selected, stats)


@pytest.mark.parametrize('field', ['natural', 'parts', 'host', 'grid', 'helper'])
def test_pilot_split_from_packet_not_analytical_geometry(field):
    frame = {'rows': [dict(id='case', natural=3, parts=1, tiles=8)]}
    bound = {'case': {}}
    for arm, parts in [('S', 3), ('T', 1)]:
        main = dict(natural=3, gsu=parts, groups=8 * parts, raw=[1, parts, 32 << 22, 8 * parts])
        bound['case'][arm] = dict(launches=[main, {}] if parts > 1 else [main])
    g1.geometry(frame, bound)
    launches = bound['case']['S']['launches']
    if field == 'natural':
        launches[0]['natural'] = 1
    elif field == 'helper':
        launches.pop()
    else:
        launches[0]['raw'][{'parts': 1, 'host': 2, 'grid': 3}[field]] *= 2
    with pytest.raises(ValueError, match='serialized split'):
        g1.geometry(frame, bound)
