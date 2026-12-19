"""Usage: tools/gfx1201_10/cpu.sh -m pytest -q tools/burst12/test_transfer.py (synthetic, no measurements)."""

import struct

import pytest

from burst12 import account, rates95, score95, transfer, variant
from graph_origami.evidence import sha
from sk11.packets import magic


def test_alias_fixed_point_includes_non_candidate_bridges():
    initial = {axis: {axis + '0'} for axis in transfer.IDENTITY}
    identities = [{axis: axis + str(index) for axis in transfer.IDENTITY} for index in range(1, 5)]
    identities[0]['code'] = 'code0'
    identities[1]['symbol'] = 'symbol1'
    identities[2]['numeric_uid'] = 'numeric_uid2'
    transfer.expand(initial, list(reversed(identities)))
    assert initial['body'] == {'body0', 'body1', 'body2', 'body3'}


def test_sampling_and_global_duplicates():
    ready = {str(index): dict({axis: str(index) for axis in transfer.AXES}, reduction='tree' if index < 30 else 'parallel',
                              file=f'{index % 2:02}') for index in range(81)}
    first, repeat, stats = transfer.selection(ready)
    assert len(first) == 48 and len(repeat) == 12 and set(repeat) <= set(first)
    assert all(group['files'] == {'00': 12, '01': 12} and group['descriptive_only'] for group in stats.values())
    assert transfer.selection(dict(reversed(list(ready.items())))) == (first, repeat, stats)
    ready[first[-1]]['body'] = ready[first[0]]['body']
    with pytest.raises(ValueError, match='reused case'):
        transfer.selection(ready)


def test_unavailable_cache_hint_is_not_a_free_estimate():
    row = dict(macro=[64, 64, 64], hints=[0, 6], shape=[64, 384, 1, 2048], layout='NN')
    assert not rates95.rejects_hint(row)
    assert rates95.rejects_hint(dict(row, layout='NT'))
    assert rates95.rejects_hint(dict(row, shape=[64, 384, 1, 2046]))
    assert not rates95.rejects_hint(dict(row, layout='NT', hints=[0, 0]))


def synthetic():
    size = dict(LocalSplitU=1, globalAccumulation=4, workspaceSizePerElemC=4, globalSplitU=0, clusterDim=[1, 1],
                adaptiveGemm=0, useSubtileImpl=False, CUOccupancy=2, waveNum=4, WavefrontSize=64,
                workGroupMapping=1, workGroupMappingXCCGroup=-1, workGroupMappingXCC=4)
    recipe = dict(size=size, transA='N', transB='T', swizzleA=False, swizzleB=False)
    row = dict(shape=[64, 64, 1, 8192], macro=[16, 16, 128], parts=8, frame=True, assignment='Hybrid',
               reduction='parallel', iters=64, even=True, grid=128, workspace=131072, packed=212, segment=216,
               writable_su=False, uid='uid', index=17, symbol='main', threads=256, recipe=recipe,
               internal=dict(version=3, perTileExtraIters=True, gsu=False, staggerU=False))
    objects = dict(main='image', helper='image2', helper_symbols=dict(post=dict(packed=128, segment=384)))

    def call(symbol, groups, words):
        raw = struct.pack(f'<{len(words)}I', *words)
        return dict(raw=words, sha=sha(raw), symbol=symbol, groups=groups, width=256)

    arms = {}
    for label in ('S', 'T'):
        parallel = label == 'S'
        grid = 128 if parallel else 16
        words = [1, 0, 1074003969, grid, 64, 64, 1, 8192, 1, 0, 2, 0, 64, 524288, 64, 524288,
                 0 if parallel else 6, 0, 64, *magic(64), 8 if parallel else 64, grid, 8 if parallel else 16,
                 0x3f800000, 0, 4 if parallel else 0, 0] + [4 if parallel else 3, 0] * 2 + [64, 4096] * 2 + [0] * 17
        launches = [call('main', grid, words)]
        if parallel:
            post = [3, 0, 4, 0, 3, 0] + [0] * 4 + [0x3f800000] + [0] * 4 + [64, 4096] * 3 + [0, 64, 64, 1, 8] + [0] * 6
            launches.append(call('post', 4, post))
        arms[label] = dict(flags='111111', uid='uid', pick=17, gsu=0, grid=grid, budget=256 << 20 if parallel else 0,
                           workspace=131072 if parallel else 0, reduction='parallel' if parallel else 'tree', launches=launches)
    return row, arms, objects


@pytest.mark.parametrize('arm,call,slot', [('S', 0, 20), ('T', 0, 23), ('S', 1, 25), ('S', 0, 28), ('T', 0, 1)])
def test_full_packet_recheck(arm, call, slot):
    row, arms, objects = synthetic()
    assert transfer.check_pair(row, arms, objects)['tiles'] == 16
    launch = arms[arm]['launches'][call]
    launch['raw'][slot] ^= 1
    launch['sha'] = sha(struct.pack(f"<{len(launch['raw'])}I", *launch['raw']))
    with pytest.raises(ValueError, match='normalized packet'):
        transfer.check_pair(row, arms, objects)


def test_discordant_sign_ties_and_null_veto():
    def label(observed, forecast, resolved=True):
        return dict(observed=observed, predicted_pct={'F0': forecast}, resolved=resolved)

    assert score95.sign([label(1, 1)])['exact_one_sided'] is None
    report = score95.sign([label(2, 0), label(-4, -2), label(-3, -1), label(-1, -2, False)])
    assert (report['F0_only'], report['always_slower_only'], report['exact_one_sided']) == (2, 1, .5)
    assert variant.null([[0, 0], [0, 0]], [.001, .001])['passed']
    assert not variant.null([[0, 0], [.1, .1]], [.001, .001])['passed']
    assert not variant.null([[0, 0], [0, 0]], [.001, .3])['passed']


def test_unallocated_duplicate_is_not_an_observation():
    ids = {'42': 'd12-test'}
    duplicate = b'42|pt-d12-test|FAILED|1:0|00:00:00|01|None|01|\n'
    result = b'42|pt-d12-test|FAILED|3:0|00:00:12|01|02|14|\n'
    report = account.check_rows(ids, duplicate + result)
    assert report['42']['startup_duplicate'] and report['42']['code'] == '3:0'
    for bad in (duplicate, result * 2, duplicate * 2 + result, result.replace(b'FAILED', b'PENDING'),
                result.replace(b'd12', b'm12')):
        with pytest.raises(ValueError):
            account.check_rows(ids, bad)
