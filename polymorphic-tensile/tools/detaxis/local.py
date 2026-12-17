"""Usage: PYTHONPATH=tools python3 -B -m detaxis.local [--write]. D15 CPU exclusion proof only."""

import argparse
from collections import Counter
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory

import yaml

from detaxis.registry import BASE, LEDGER, STEER, blob
from graph_core import ceil_div, effective_su, stride_shift
from graph_origami.evidence import ROOT, encode, git, publish, require, sha, unique, verified
from graph_origami.fresh import equality
from graph_origami.panel import LOGIC, validate_uid


TOOL = '7f277940cdb7bf3cb2b5eb3b800df48aeaa1f327'
RULE = '6138036103cb94139ea83169f70f5cf68ac1f159'
OUTPUT = ROOT / 'graph/edits/codex-detaxis-local.json'


def tiers():
    git('merge-base', '--is-ancestor', STEER, TOOL)
    git('merge-base', '--is-ancestor', TOOL, 'origin/pt/graph-steer-7')
    with TemporaryDirectory() as folder:
        root = Path(folder)
        for version in (6, 7):
            tool = root / f'steer{version}/exposure_ledger.py'
            tool.parent.mkdir()
            tool.write_bytes(blob(TOOL, 'tools/' + str(tool.relative_to(folder))))
        ledger = root / 'ledger.json'
        ledger.write_bytes(blob(STEER, 'graph/steer7/exposure-ledger.json'))
        load = run_path(str(root / 'steer7/exposure_ledger.py'))['load']
        return load(argparse.Namespace(ledger=ledger, ledger_sha256=LEDGER))


def screen():
    git('merge-base', '--is-ancestor', BASE, 'origin/polymorphic-tensile')
    git('merge-base', '--is-ancestor', RULE, 'origin/pt/codex-detaxis')
    directory = LOGIC / 'gfx1201/GridBased'
    tree = directory.relative_to(ROOT.parent).as_posix()
    files = git('ls-tree', '--name-only', f'{BASE}:{tree}').splitlines()
    require(len(files) == 42, 'incomplete GridBased source tree')
    excluded = tiers()
    tables, controls, counts = {}, [], Counter()
    for name in files:
        raw = verified(directory / name, BASE)
        if raw.startswith(b'- '):
            header = yaml.load(b'\n- '.join(raw.split(b'\n- ', 5)[:5]), Loader=yaml.CSafeLoader)
            require(len(header) == 5 and header[2] == 'gfx1201', 'wrong logic header')
            problem = header[4]
        else:
            header = yaml.load(raw.split(b'\nSolutions:', 1)[0], Loader=yaml.CSafeLoader)
            require(header['ArchitectureName'] == 'gfx1201', 'wrong logic architecture')
            problem = header['ProblemType']
        types = [problem.get(key, problem['DataType']) for key in ('DataTypeA', 'DataTypeB')]
        if types != [4, 4] or problem['DestDataType'] != 4 or not problem['TransposeB']:
            continue
        original, states, exact = equality(raw)
        require(original == problem and problem['TransposeA'] and problem['UseBias'] == 1,
                'unexpected TT/NT family')
        picks = unique((tuple(shape), choice[0]) for shape, choice in exact)
        tables[name] = dict(layout='TT', sha256=sha(raw), solutions=len(states), keys=len(picks))
        for (rows, cols, batch, depth), index in picks.items():
            require(type(index) is int and index >= 0 and index in states, 'unbound ExactLogic index')
            state = states[index]
            if state['StaggerUMapping'] != 1 or not state['StaggerU']:
                continue
            counts['natural_N'] += 1
            height, width, step = (state[key] for key in ('MacroTile0', 'MacroTile1', 'DepthU'))
            if (batch != 1 or min(ceil_div(rows, height), ceil_div(cols, width)) <= 1
                    or not 0 < depth <= 16384 or max(rows, cols) > 16384 or rows * cols > 2**24
                    or (rows + cols) * depth > 2**27 or depth % step):
                counts['outside_shape_or_tail'] += 1
                continue
            macro = f'gfx1201|f16|{height}|{width}|{step}'
            tier = next((key for key in ('hard', 'soft') if macro in excluded[key]['macro']), None)
            if tier:
                counts[tier + '_macro'] += 1
                continue
            shift = stride_shift(state['StaggerUStride'], step, 2)
            require(shift == state['_staggerStrideShift'] and state['GlobalSplitU'] == state['LocalSplitU'] == 1,
                    'unresolved shift or split')
            effective = effective_su(state['StaggerU'], shift, depth, step, 1, state['PrefetchGlobalRead'])
            starts = min(max(1, effective), ceil_div(cols, width))
            require(starts == 1, 'possible active key: full admission required')
            controls.append(dict(logic_index=index, uid=validate_uid(state['SolutionUID']), M=rows, N=cols,
                                 batch=batch, K=depth, DU=step, SU=state['StaggerU'], shift=shift,
                                 effective=effective, starts=starts))
    require(len(tables) == len(controls) == 1 and counts['natural_N'] == 176, 'unexpected source coverage')
    return dict(schema='codex-detaxis/screen/1', edit_ops=['add_node(USO,mode=2)', 'set(StaggerU=$E1_SU) if eligible'],
                nodes=['USO', 'StaggerU', 'StaggerUMapping', 'SU_eff', 'K_START_SPREAD'],
                edges=['der:StaggerUMapping->K_START_SPREAD', 'der:SU_eff->K_START_SPREAD',
                       'der:tiles1->K_START_SPREAD', 'clamp:USO2->StaggerUMapping'],
                regime='D15: gfx1201 GridBased FP16 inputs and output, TT/NT, natural multi-start N driver',
                evidence=dict(rule=RULE, base=BASE, tree=tree, headers=len(files), tables=tables,
                              ledger=STEER, ledger_sha256=LEDGER, tool=TOOL),
                counts=counts, remaining_single_start=controls, eligible_upper_bound=0,
                predicted_delta=dict(path='No fresh active N driver after typed macros and device clamp',
                                     time_pct=None), measured_delta=None,
                verdict='No panel. Source exclusions only, not release admission, bitwise or timing evidence.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    publish(OUTPUT, encode(screen()), args.write)
