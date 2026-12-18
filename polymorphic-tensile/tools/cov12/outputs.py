#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12.outputs amax gradient auxiliary x3out [--write]."""

import argparse
from collections import Counter

import yaml

from cover11.census import sections
from eval10 import census as original, strata
from eval12 import history as registry
from graph_origami.evidence import ROOT, encode, parse, require, sha, verified
from perfwave9 import inventory
from perfwave9.panel import compact, save, uid_number
from sk11 import fresh
from tcov11 import limits, releases, serial, tables
from xcov11 import residual

from cov12 import census, dense, history


GROUPS = {'amax': ('fp8_amax',), 'gradient': ('gradient_A', 'gradient_B', 'gradient_D', 'fp8_gradient_B'),
          'auxiliary': ('auxiliary_E', 'fp8_E'), 'x3out': ('X3_additional_output',)}
SIZES = {'amax': 33, 'gradient': 31, 'auxiliary': 22, 'x3out': 12}
SIDE = 'graph/codex-tcov11/side-dense.json'
X3 = 'graph/xcov11/residual-485902289c6.json'
PIN = 'd68c223e5e4'


def check_amax(item):
    size = item['sizeMapping']
    guards = [pred['value'] for pred in item['problemPredicate']['value'] if pred['type'] == 'AmaxDCheck']
    require(item['problemType']['outputAmaxD'] and guards == [True] and size['globalSplitU'] == 1
            and size['tileProcessingStrategy'] == 'None' and size['globalAccumulation'] == 2,
            'changed amax contract')


def serialized(group, files, prior):
    result = {}
    for name, layouts in tables.groups('side').items():
        if not any(entry['path'] in files for entry in layouts.values()):
            continue
        for job in inventory.tables({name: releases.folder(name)}):
            _, folder, prefix = job
            table = folder / (prefix + '.dat.zlib')
            records = inventory.read(table)['solutions']
            problem = records[0]['problemType']
            layout = ''.join('T' if problem['trans' + side] else 'N' for side in 'AB')
            path = layouts[layout]['path']
            if path not in files:
                continue
            entry, old = files[path], prior[path]
            require(path not in result and old['table'] == sha(table.read_bytes()) and old['solutions'] == len(records)
                    and old['source'] == entry['source'] and old['keys'] == entry['keys']
                    and old['class_name'] in GROUPS[group] and all(row['problemType'] == problem for row in records),
                    'unbound side-output table')
            raw = (original.BASE / path).read_bytes()
            source = sections(raw)[0]
            require(sha(raw) == entry['source'] and all(bool(source.get(key)) == problem[key[0].lower() + key[1:]]
                    for key in ('UseE', 'OutputAmaxD')) and bool(source.get('Gradient')) == problem['useGradient'],
                    'output ABI drift')
            entry.update(release=name, table=old['table'], solutions=len(records), use_e=problem['useE'],
                         gradient=problem['useGradient'], bias_src=source.get('BiasSrc'), amax=problem['outputAmaxD'])
            if group == 'amax':
                for record in records:
                    check_amax(record)
                entry.update(serialized_guard='AmaxDCheck=true; fixed GSU=1; GA2',
                             refusal='GSU=2 violates AmaxDCheck and no natural removal exists')
                result[path] = None
            else:
                require((problem['useGradient'] and source['BiasSrc'] == old['class_name'][-1]) if group == 'gradient'
                        else (problem['useE'] and not problem['useGradient']), 'wrong gradient or E family')
                header, items, keys = serial.read(job, layouts)
                require(header.items() <= old.items(), 'changed ELF or exact selector')
                entry['image'] = header['image']
                result[path] = (header, items, keys)
    require(result.keys() == files.keys(), 'incomplete output population')
    return result


def close(files, directory, revisions):
    blocked, entries, _, proof = history.closure(revisions)
    for _, items, _ in directory.values():
        for item in items.values():
            recipe = item['recipe']
            entries.append([str(uid_number(recipe['uid'])), recipe['symbol_sha256'],
                            item['abi']['body'], item['abi']['code']])
    fresh.close(blocked, entries)
    proof['expanded'] = registry.digest({key: blocked[key] for key in fresh.packets.KEYS})
    for path, args in directory.items():
        before, _ = serial.scan(*args, dict(problem=set(), macro=set()))
        after, possible = serial.scan(*args, blocked)
        require('allocation_bound' not in before, 'needs a physical-envelope audit')
        files[path].update(before=before, after=after, prewire=[{'problem': item['problem'], 'uid': item['uid']}
                                                            for item in possible])
        files[path]['refusal'] = ('no priced separate E store or conversion in P1' if files[path]['use_e']
                                  else 'no admissible gradient schedule or new verified gradient service')
    return proof


def x3(files, prior, revisions):
    require(prior == residual.output_limits(residual.sources()[1]) and prior.keys() == files.keys(),
            'different X3 output set')
    blocked, _, _, proof = history.closure(revisions)
    for path, entry in files.items():
        row = prior[path]
        require(row['source'] == entry['source'] and entry['keys'] == 1 and row['unbound']
                and row['exceeds_space'] == (row['logical_minimum_bytes'] > strata.SPACE), 'changed X3 bounds')
        document = yaml.load((original.BASE / path).read_bytes(), Loader=yaml.CSafeLoader)
        entry.update(**row, solutions=len(document['Solutions']), problem_exposed=row['problem'] in blocked['problem'],
                     refusal='over logical workspace limit' if row['exceeds_space'] else 'no E + gradient service')
    return proof


def report(group, output):
    population = verified(census.OUTPUT, PIN)
    files = {path: dict(row, measured_delta=None, p1_method=None, serialized_launch=None)
             for path, row in parse(population)['files'].items()
             if row['first_reason'].removeprefix('unbound_') in GROUPS[group]}
    require(len(files) == SIZES[group], 'unexpected output population')
    prior = verified(X3 if group == 'x3out' else SIDE, census.EVAL)
    inputs = dict(residual=sha(population), prior=sha(prior), eval=census.EVAL, model=census.MODEL,
                  pricing=sha(verified('tools/model12/pricing.py', census.MODEL)), backend=limits.backend())
    revisions = parse(output.read_bytes())['closure']['tips'] if output.exists() and group != 'amax' else history.tips()
    if group == 'x3out':
        closure = x3(files, parse(prior)['additional_output'], revisions)
    else:
        directory = serialized(group, files, parse(prior)['files'])
        if group == 'amax':
            paths = ['tensilelite/SolutionStructs/Solution.py', 'include/Tensile/ContractionProblemPredicates.hpp']
            guards = dense.witnesses([dense.TENSILE + path for path in paths])
            require(b'OutputAmaxD requires GlobalSplitU=1' in guards[dense.TENSILE + paths[0]] and
                    b'problem.getParams().gsu() == 0 || problem.getParams().gsu() == 1' in guards[dense.TENSILE + paths[1]],
                    'recheck amax guard')
            inputs['guards'] = {key: sha(data) for key, data in guards.items()}
            closure = None
        else:
            closure = close(files, directory, revisions)
    counts = dict(files=len(files), keys=sum(row['keys'] for row in files.values()),
                  solutions=sum(row['solutions'] for row in files.values()),
                  owners=Counter(row['owner'] for row in files.values()), bindable_files=0,
                  prewire=sum((Counter(row.get('after', {})) for row in files.values()), Counter()))
    return dict(schema='cov12/outputs/1', files=files, inputs=inputs, closure=closure, counts=counts, rows=[],
                registration=False, scope='No release; pre-wire possibilities are not dispatches or prices.')


def publish(group, write):
    output = census.OUT / f'supply-{group}.json'
    document = report(group, output)
    record = dict(schema='cov12/guard/1', id='codex-cov12-' + group, regime='gfx942 304 CU P1 ' + group,
                  nodes=['GlobalSplitU', 'WORKSPACE', 'POSTGSU', 'TIME'], structural_changes=[],
                  edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'],
                  ops=['require same incumbent GSU edit', 'guard side-output semantics at both endpoints'],
                  graph_path='GSU -> partials -> extra output / reduction -> no defined Origami difference',
                  predicted_delta=None, measured_delta=None,
                  evidence=dict(supply=str(output.relative_to(ROOT)), sha256=sha(compact(document)),
                                inputs=document['inputs'], counts=document['counts']))
    save(output, compact(document), write)
    save(ROOT / 'graph/edits' / f'codex-cov12-{group}.json', encode(record), write)
    print(group, sha(compact(document)), document['counts'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('groups', nargs='+', choices=GROUPS)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    for name in args.groups:
        publish(name, args.write)
