"""Usage: from detaxis.axis import predict, compare (CPU, before looking at gates)."""

from graph_core import ceil_div, correctness, effective_su, tiles_along
from graph_origami.evidence import require


AXES = ('rows', 'cols')
EDGES = ['der:StaggerUMapping->K_START_SPREAD', 'der:SU_eff->K_START_SPREAD',
         'der:tiles0->K_START_SPREAD', 'der:tiles1->K_START_SPREAD', 'breaks:row', 'breaks:col']


def predict(cell, size, word):
    """Graph predicates for resolved, single-split, dense static-grid GEMM only."""
    require(all(type(cell[name]) is int and cell[name] > 0
                for name in ('M', 'N', 'K', 'DU', 'MT0', 'MT1', 'GSU', 'batch'))
            and cell['batch'] == cell['GSU'] == 1 and min(cell['M'], cell['N']) > 1
            and cell['arch'] == 'gfx942' and cell['transA'] in ('T', 'N') and cell['transB'] in ('T', 'N')
            and cell['layoutA'] == 'natural' and cell['dtype'] == cell['dtypeB'] in ('f16', 'bf16')
            and size['macroTile'] == [cell['MT0'], cell['MT1'], 1] and size['depthU'] == cell['DU'],
            'outside static single-split scope')
    stagger, shift, mapping, prefetch = (size[name] for name in
                                        ('staggerU', 'staggerStrideShift', 'staggerUMapping', 'PrefetchGlobalRead'))
    require(all(type(value) is int for value in (stagger, shift, mapping, prefetch, word))
            and mapping in (0, 1) and 0 <= stagger < 256 and not (stagger & (stagger - 1))
            and 0 <= shift <= 31 and stagger << shift < 2**32 and prefetch >= 0,
            'unsupported stagger or driver')
    low = 1 | size['globalSplitUCoalesced'] << 15 | size['globalSplitUWorkGroupMappingRoundRobin'] << 14
    require(word == low | stagger << 16 | shift << 24 | mapping << 29, 'packet disagrees with solution')
    state = {key: cell[key] for key in ('arch', 'dtype', 'dtypeB', 'transA', 'transB', 'layoutA',
                                         'M', 'N', 'K', 'DU', 'MT0', 'MT1', 'batch', 'GSU')}
    clauses = correctness(dict(state, SU=stagger, shift=shift, mapping=mapping, PGR=prefetch))
    effective = effective_su(stagger, shift, cell['K'], cell['DU'], 1, prefetch)
    tiles = (ceil_div(cell['M'], cell['MT0']), ceil_div(cell['N'], cell['MT1']))
    starts = min(max(1, effective), tiles_along(mapping, *tiles, 1))
    preserved = [axis for axis, key in zip(AXES, ('ROW_UNIFORM', 'COL_UNIFORM')) if clauses[key]]
    require(clauses['ACCUMULATION'] == 'single' and preserved ==
            (list(AXES) if starts == 1 else [AXES[1 - mapping]]), 'graph/driver inconsistency')
    return dict(word=word, mapping=mapping, driver='MN'[mapping], effective=effective,
                starts=starts, preserved=preserved)


def compare(prediction, differences):
    require(set(differences) == set(AXES) and all(type(value) is int and value >= 0
                                                 for value in differences.values()), 'incomplete axis gate')
    failed = [axis for axis in AXES if differences[axis]]
    return dict(differences=differences, failed=failed,
                violations=[axis for axis in prediction['preserved'] if axis in failed])
