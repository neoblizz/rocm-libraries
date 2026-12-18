#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx950_11.census [--write --ledger]"""

import argparse
from collections import Counter, defaultdict
from math import prod
from pathlib import Path
import re
import runpy
import subprocess

import yaml

from cover11 import census as cover, releases
from graph_origami.evidence import ROOT, git, require, sha
from graph_origami.panel import LOGIC, validate_uid
from perfwave9.panel import compact, save
from steer8.wave2_sample import size_class


BASE = LOGIC / 'gfx950'
TREE = 'ca83e2e2074a4bd0e7dbe574fccc51f156fb10a4'
OUT = ROOT / 'graph/gfx950-11'
DATA = Path.home() / 'pt-data/codex-gfx950-11'
OUTPUT = OUT / 'census.json'
RESERVED = OUT / 'reserved.json'
POLICY = ROOT.parent / 'projects/hipblaslt/tensilelite/tensilelite/ExecutionPolicy.py'
normalize = runpy.run_path(str(POLICY))['normalize_execution_policy_with_defaults']
ACCUMULATION = {'MultipleBuffer': 'GA2', 'MultipleBufferSingleKernel': 'GA3',
                'PartialsBuffer': 'GA4', 'SingleBuffer': 'GA1', 'null': 'none'}
FIELDS = re.compile(rb'^(?:  )?(SolutionIndex|MacroTile0|MacroTile1|_GlobalAccumulation|GlobalSplitU): (\S+)', re.M)
SPLITS = ('GA2/add', 'GA2/remove', 'GA3/add', 'GA3/remove')
STAGES = ('point', 'bound', 'editable', 'compatible', 'auto_only')


def load(raw):
    return yaml.load(raw, Loader=yaml.CSafeLoader)


def interface(problem, family):
    dtype, _ = cover.axes(problem)
    reason = cover.prior.reason(problem, dtype)
    if family == 'Origami':
        return None, 'prediction_no_exact_incumbent'
    if family == 'Range':
        return None, 'range_interval_not_point'
    if reason == cover.PASS:
        return 'L', reason
    if family == 'GridBased' and reason not in ('sparse_or_swizzled', 'not_strided_dense'):
        typed = releases.secondary(problem)
        if typed:
            return typed[0], cover.PASS
        if releases.classify(problem):
            return 'x1', cover.PASS
        if reason == 'not_xfloat32_math' and problem.get('F32XdlMathOp') == 0:
            if cover.prior.reason(dict(problem, F32XdlMathOp=10), dtype) == cover.PASS:
                return 'x3f', cover.PASS
    return None, reason


def shape_refusal(shape, problem, state, extension):
    rows, cols, batch, depth = shape[:4]
    if batch != 1 or min(rows, cols, depth) < 2:
        return 'batch_or_degenerate'
    strides = [rows, rows, depth if problem['TransposeA'] else rows, cols if problem['TransposeB'] else depth]
    if len(shape) != 4 and shape[4:] != strides:
        return 'noncanonical_strides'
    if depth % 2 or depth > 65536 or depth < 2 * state['DepthU']:
        return 'exact_pattern_or_split_depth'
    height, width = state['MacroTile0'], state['MacroTile1']
    tiles = -(-rows // height) * -(-cols // width)
    if (4 * ((rows + cols) * depth + rows * cols) > 640 << 20 or 8 * rows * cols > 128 << 20
            or 8 * tiles * height * width > 256 << 20 or max(rows, cols) * depth > 2**32 - 256):
        return 'address_or_workspace_budget'
    if state.get('LocalSplitU', 1) != 1:
        return 'local_split'
    if not (state['BufferLoad'] and state['BufferStore'] and state.get('_WorkspaceSizePerElemC') == 4
            and not state.get('AdaptiveGemm') and not state.get('AdaptiveGemmNTAB')
            and state['StaggerUMapping'] in (0, 1) and state['WorkGroupMappingXCCGroup'] == -1
            and state['WorkGroupMappingXCC'] in (1, 2, 4, 8) and 0 < state['WorkGroupMapping'] <= 32767
            and not state.get('SpaceFillingAlgo')):
        return 'schedule'
    internal = state.get('InternalSupportParams', {})
    if any(internal.get(key) is False for key in ('SupportCustomStaggerU', 'UseUniversalArgs', 'SupportCustomWGM')):
        return 'control_word'
    if extension == 'x2g' and (state.get('_WorkspaceSizePerElemBias') != 4 or problem['TransposeA']
                               or not problem['TransposeB']):
        return 'gradient_abi'
    if prod(state['WorkGroup']) not in (128, 256):
        return 'workgroup'
    expected = {'x2g': 16, 'x2i': 32, 'x1': 32, 'x2v': 32, 'x3f': 4, 'L': 8 if problem['DataType'] == 0 else 16}
    if state['MatrixInstruction'] != [16, 16, expected[extension], 1]:
        return 'matrix_instruction'
    if state['NonTemporalA'] or state['NonTemporalB']:
        return 'outside_zero_hint_contract'
    return None


def split_screen(shape, problem, state, extension):
    if state['TileProcessingStrategy'] != 'None' or state['WorkAssignment'] != 'StaticGrid':
        return 'not_static'
    if not state.get('InternalSupportParams', {}).get('SupportUserGSU', True):
        return 'user_split_disabled'
    if state['GlobalSplitU'] not in (-1, 1):
        return 'fixed_split_not_in_L'
    return shape_refusal(shape, problem, state, extension)


def index_solutions(raw, defaults):
    macros, modes, settings = Counter(), Counter(), Counter()
    states = {}
    for entry in raw.split(b'\n- ')[1:]:
        fields = dict(FIELDS.findall(entry))
        if b'MacroTile0' in fields and b'MacroTile1' in fields:
            macro = cover.prior.macro_class(int(fields[b'MacroTile0']), int(fields[b'MacroTile1']))
        else:
            require(b'CustomKernelName:' in entry, 'missing macro tile')
            macro = 'custom-unbound'
        mode = ACCUMULATION.get(fields.get(b'_GlobalAccumulation', b'').decode(), 'unbound')
        setting = int(fields[b'GlobalSplitU']) if b'GlobalSplitU' in fields else defaults.get('GlobalSplitU')
        macros[macro] += 1
        modes[mode] += 1
        settings[str(setting)] += 1
        if b'SolutionIndex' in fields:
            number = int(fields[b'SolutionIndex'])
            if number in states:
                states[number] = ('ambiguous-index', 'unbound', None, None)
                continue
            state = None
            if mode in ('GA2', 'GA3'):
                state = normalize(load(b'  ' + entry), defaults)
                require(state['GlobalSplitU'] == setting and state['SolutionIndex'] == number, 'default resolution')
            states[number] = (macro, mode, setting, state)
    require(macros and '-1' not in settings,
            'empty file or new auto GSU: bind compute units and synchronizer before counting')
    return macros, modes, settings, states


def inspect(path):
    relative = path.relative_to(BASE)
    family = relative.parts[1]
    raw = path.read_bytes()
    problem, solutions, exact = cover.sections(raw)
    defaults = load(cover.prior.section(raw, b'DefaultSolution')) if b'\nDefaultSolution:\n' in raw else {}
    dtype, layout = cover.axes(problem)
    extension, reason = interface(problem, family)
    legacy = raw.startswith(b'- {MinimumRequiredVersion:')
    macros, modes, settings, states = index_solutions(solutions, defaults)
    entries = load(exact) or []
    require(len(entries) == exact.count(b'\n- - ') and (family == 'Origami') == (not entries), 'keys: ' + str(relative))
    strata, key_modes, cuts = Counter(), Counter(), Counter()
    supply = defaultdict(Counter)
    candidates = []
    for shape, choice in entries:
        macro, mode, setting, state = states.get(choice[0], ('missing-index', 'unbound', None, None))
        key_modes[mode] += 1
        if family == 'Range':
            cuts['range_interval_not_point'] += 1
            continue
        rows, cols, batch, depth = shape[:4]
        strata[macro + '/' + size_class(rows, cols, depth)] += 1
        if mode not in ('GA2', 'GA3'):
            cuts['not_GA2_GA3/' + mode] += 1
            continue
        require(setting >= 1, 'unresolved GSU')
        band = mode + ('/add' if setting == 1 else '/remove')
        supply['point'][band] += 1
        if not extension:
            cuts[reason] += 1
            continue
        supply['bound'][band] += 1
        refusal = split_screen(shape, problem, state, extension)
        if refusal not in ('not_static', 'user_split_disabled', 'fixed_split_not_in_L'):
            supply['editable'][band] += 1
        cuts[refusal or 'pending_serialization'] += 1
        if not refusal:
            supply['compatible'][band] += 1
            candidates.append(dict(path=str(relative), source=sha(raw), index=choice[0], uid=state['SolutionUID'],
                                   problem=f'gfx950|{rows}|{cols}|{depth}|{batch}', key=shape, direction=band,
                                   stored=setting, abi=extension, macro=macro, layout=layout, dtype=dtype))
    require(sum(cuts.values()) == sum(key_modes.values()) == len(entries), 'lost a key')
    record = dict(family=family, sha256=sha(raw), legacy=legacy, reason=reason, abi=extension,
                  dtype=dtype, layout=layout, solutions=sum(macros.values()), by_macro=macros,
                  keys=len(entries), by_macro_size=strata, solution_modes=modes, stored_gsu=settings,
                  key_modes=key_modes, cuts=cuts, supply=supply)
    return str(relative), record, candidates


def aggregate(files):
    counts = cover.totals(files)
    for name in ('solution_modes', 'stored_gsu', 'key_modes', 'cuts'):
        counts[name] = sum((item[name] for item in files.values()), Counter())
    counts['supply'] = {stage: {band: sum(item['supply'].get(stage, {}).get(band, 0) for item in files.values())
                                 for band in SPLITS} for stage in STAGES}
    require(sum(counts['key_modes'].values()) == counts['exact_keys'] == sum(counts['cuts'].values()), 'key drift')
    require(sum(counts['solution_modes'].values()) == counts['solutions'] == sum(counts['stored_gsu'].values()),
            'solution drift')
    return counts


def census():
    folder = BASE.relative_to(ROOT.parent).as_posix()
    require(git('rev-parse', 'HEAD:' + folder) == TREE, 'different gfx950 tree')
    listing = git('ls-tree', '-r', '--name-only', TREE).splitlines()
    require(listing == sorted(str(path.relative_to(BASE)) for path in BASE.rglob('*.yaml')), 'different file set')
    require(not git('diff', '--name-only', 'HEAD', '--', str(BASE), str(POLICY)), 'modified inputs')
    files, candidates = {}, []
    for path in sorted(listing, key=lambda name: (not name.startswith('gfx950/GridBased/'), name)):
        name, record, rows = inspect(BASE / path)
        files[name] = record
        candidates.extend(rows)
    by_reason = {reason: cover.totals({name: item for name, item in files.items() if item['reason'] == reason})
                 for reason in sorted({item['reason'] for item in files.values()})}
    by_directory = {prefix: aggregate({name: item for name, item in files.items() if name.startswith(prefix + '/')})
                    for prefix in sorted({'/'.join(name.split('/')[:2]) for name in files})}
    screened = {name: item for name, item in files.items() if item['abi']}
    require(sum(item['files'] for item in by_directory.values()) == len(files), 'directory overlap')
    return dict(schema='gfx950-11/source/1', format='cover11/source/1', tree=TREE, files=files,
                all=aggregate(files), by_directory=by_directory, by_first_reason=by_reason,
                screened=cover.summarize(screened), candidates=candidates,
                units='Unweighted YAML entries. ExactLogic counts include Range intervals, never point strata. '
                      'Source upper bounds only: unknown occupancy, code, packets and admission await release. '
                      'point = GA2/3; bound = ABI; editable = static and user-split, stored 1; compatible = '
                      'also shape/schedule screen; auto_only requires stored -1 (absent). No deduplication.')


def ledger(kind, path, summary):
    record = dict(kind='gfx950-11-' + kind, artifact=str(path.relative_to(ROOT)), sha256=sha(path.read_bytes()),
                  summary=summary)
    subprocess.run([ROOT / 'orchestration/bin/ptq', 'ledger-add', compact(record).decode()], check=True)


def reserve(result):
    candidates = result['candidates']
    path, = {item['path'] for item in candidates}
    raw = (BASE / path).read_bytes()
    require(sha(raw) == result['files'][path]['sha256'], 'different reservation file')
    document = load(raw)
    entries = {state['SolutionIndex']: validate_uid(state['SolutionUID']) for state in document['Solutions']}
    controls = {item['uid'] for item in candidates}
    require(len(entries) == len(document['Solutions']) and controls <= set(entries.values()), 'wrong control UIDs')
    rows = [dict(logic_index=choice[0], uid=entries[choice[0]], problem=f'gfx950|{rows}|{cols}|{depth}|{batch}',
                 control=entries[choice[0]] in controls)
            for (rows, cols, batch, depth), choice in document['ExactLogic']]
    return dict(schema='gfx950-11/reserved/1', source=path, source_sha256=sha(raw), identities=rows,
                status='whole file excluded; binary bodies and aliases require serialization before any registration')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = census()
    if args.write:
        OUT.mkdir(parents=True, exist_ok=True)
    save(OUTPUT, compact(result), args.write)
    save(RESERVED, compact(reserve(result)), args.write)
    print(sha(OUTPUT.read_bytes()), cover.totals(result['files']), len(result['candidates']))
    if args.ledger:
        ledger('census', OUTPUT, result['all'])


if __name__ == '__main__':
    main()
