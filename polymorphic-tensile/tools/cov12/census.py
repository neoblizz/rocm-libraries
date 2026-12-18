#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12.census [--write]. S17 residual, no timings."""

import argparse
from collections import Counter
import re

from eval10 import census
from eval12 import gaps
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import compact, save


EVAL = '8c5ca5404f31e2c766c49bde847d78810c2663e9'
MODEL = '671aebfb541c9d06cd49a7b6486f2d839fb74770'
OUT = ROOT / 'graph/codex-cov12'
OUTPUT = OUT / 'residual-census.json'
EDIT = ROOT / 'graph/edits/codex-cov12-residual.json'
TAG = re.compile(rb'^(?:- \{Architecture: gfx942, )?CUCount: (\d+)(?=[,}\n])', re.M)


def partition(path):
    digit = sha(path.encode('utf-8'))[0]
    return dict(digit=digit, owner='codex-sweep12p' if digit < '8' else 'codex-sweep12s')


def required_cus(path, raw, native):
    values = TAG.findall(raw)
    require(len(values) == 1, 'missing or ambiguous CU predicate: ' + path)
    value = int(values[0])
    require(path.split('/')[0] == f'gfx942_{value}cu' and value != native, 'changed CU gate: ' + path)
    return value


def report():
    manifest = {}

    def load(filename):
        raw = verified(filename, EVAL)
        manifest[str((ROOT / filename).relative_to(ROOT))] = sha(raw)
        return parse(raw)

    prior = load(gaps.OUTPUT)
    population = load('graph/eval10/l-census.json')
    covered = set(load('graph/eval12/mi300x-coverage.json')['files'])
    unkeyed = load('graph/cover11/unkeyed.json')['files']
    source = population['files']
    require(len(source) == 859 and len(covered) == 143 and covered < source.keys() and
            source.keys() - covered == prior['files'].keys() and prior['policy'] == gaps.policy() and
            prior['policy']['pin'] == MODEL and population['tree'] == git('rev-parse', 'HEAD:' + population['base']),
            'not the S17 population and P1 policy')
    rows = {}
    for path, entry in prior['files'].items():
        logic = source[path]
        require(entry['family'] == path.split('/')[1] and entry['keys'] == logic.get('keys', entry['keys']) and
                entry['any_fresh_admissible'] == bool(entry['fresh_admissible_by_cell']), 'inconsistent source')
        item = dict(source=logic['sha256'], source_reason=logic['reason'], bindable_now=entry['any_fresh_admissible'],
                    **partition(path), **{field: entry[field] for field in ('dtype', 'layout', 'family', 'keys',
                                                                          'stage', 'first_reason')})
        if path in unkeyed:
            require(not item['keys'] and entry['first_reason'] == logic['reason'], 'changed selector')
            item.update({key: unkeyed[path][key] for key in ('library', 'metric', 'mode', 'policies', 'solutions')})
        elif logic['reason'] == 'different_cu_count':
            raw = (census.BASE / path).read_bytes()
            require(sha(raw) == item['source'], 'changed CU source')
            item['required_cus'] = required_cus(path, raw, prior['policy']['scope']['cus'])
        elif 'ignoring_history' in entry:
            item.update(extension=entry['extension'], cpu_d27=entry['cpu_d27_by_cell'],
                        allocation_refusals=entry['first_by_key'].get('allocation_bound', 0))
        rows[path] = item
    reasons = Counter(entry['first_reason'] for entry in rows.values())
    require(reasons == prior['totals']['by_first_reason'] and len(unkeyed) == 311 and
            not any(entry['bindable_now'] for entry in rows.values()), 'changed binding frontier')
    return dict(schema='cov12/residual/1', eval=EVAL, model=MODEL, tree=population['tree'], inputs=manifest,
                population=len(source), covered=len(covered), uncovered=len(rows), files=rows, by_first_reason=reasons,
                keys=sum(entry['keys'] for entry in rows.values()), by_family=prior['totals']['by_family'],
                by_required_cus=Counter(str(item['required_cus']) for item in rows.values() if 'required_cus' in item),
                partition='sha256(UTF-8 census path)[0]; 0-7 pool, 8-f Slurm; not an exclusion check',
                units='Source exact keys, not unique problems. Bindable requires a fresh end-to-end P1 route at S17. '
                      'Stage and full key diagnostics: graph/eval12/mi300x-uncovered.json:files[path].')


def edit(document):
    return dict(schema='cov12/guard/1', id='codex-cov12-residual', regime='gfx942, 304 CU, P1, S17 residual',
                ops=['guard hardware selector', 'require selected incumbent before changing the split',
                     'refuse an unbound ABI or a file without a surviving pair'], structural_changes=[],
                nodes=['CUCount', 'WorkAssignment', 'GlobalSplitU', 'GRID_FILL', 'TIME'],
                edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'],
                predicted_delta=None, measured_delta=None,
                graph_path='Hardware -> selected incumbent -> bound split -> Origami(T) - Origami(S); '
                           'no numeric prediction for an unbound pair',
                evidence=dict(path=str(OUTPUT.relative_to(ROOT)), sha256=sha(compact(document)),
                              inputs=document['inputs'], by_first_reason=document['by_first_reason']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = report()
    OUT.mkdir(parents=True, exist_ok=True)
    save(OUTPUT, compact(result), args.write)
    save(EDIT, encode(edit(result)), args.write)
    print(sha(compact(result)), result['by_family'], result['by_required_cus'], result['keys'])
