#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -BO -m chanphase.descriptive register | once PLAN_SHA (T6 CPU only)."""

import importlib.util
import sys

from chanphase import fenced, invalid, phase, run
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from guard import write


P13 = 'e288d1b189091c3167bae0768e1ec3d34781c119'
PLAN = run.FOLDER + 'p10-descriptive-plan.json'
RESULT = run.FOLDER + 'p10-descriptive.json'
NAME = 'P10 descriptive (support-restricted)'
EXCLUDE = ('C', 120)
FLOOR = phase.GROUPS * phase.REPEAT


def plan():
    refusal = parse(verified(invalid.RESULT, P13))
    audit = refusal['replacement']['counts']
    short, = audit['invalid_dispatches']
    require(refusal['evaluation'] is None and audit['floor_per_metric'] == FLOOR
            and (short['role'], short['page']) == EXCLUDE and short['ordinal'] == 5436
            and short['deficits'] == {'TCC_REQ': 15490}, 'not the published P13 support failure')
    excluded = [ordinal for ordinal, site in enumerate(phase.sites(), 1) if site[1:3] == EXCLUDE]
    require(excluded == [249, 1140, *range(5433, 5450), 5817], 'excluded set')
    artifacts = ((invalid.RESULT, P13), (invalid.EDIT, P13), (fenced.RAW, invalid.RAW), (fenced.EDIT, invalid.PIN),
                 ('tools/chanphase/phase.py', run.FIRST))
    evidence = {name: dict(commit=pin, sha256=sha(verified(name, pin))) for name, pin in artifacts}
    return dict(name=NAME, evidence=evidence, eligible_for_pricing=False, permits_next_design=False,
                rule='Keep a page iff every dispatch including its anchor meets both metric floors on the full stream.',
                floor_per_metric=FLOOR, excluded_pages=[list(EXCLUDE)], excluded_ordinals=excluded,
                kept_pages=255, kept_dispatches=5804, anchors=2040, challenges=41888, rechecks=2504,
                indexing='Compact retained pages per role and sites in order; also report original error coordinates.',
                forecast=parse(verified(fenced.EDIT, invalid.PIN))['predicted_delta'],
                limit='Post-refusal description only. P13 unchanged. One CPU look. P7 sealed. No time delta.')


def compact(site):
    purpose, role, page, within = site
    require((role, page) != EXCLUDE, 'excluded page')
    return purpose, role, page - int(role == 'C' and page > 120), within


def retained(records):
    violations = []
    for ordinal, (expected, (site, matrices)) in enumerate(zip(phase.sites(), records, strict=True), 1):
        require(site == expected, 'site order')
        for name, matrix in zip(phase.METRICS, matrices, strict=True):
            total = sum(map(sum, matrix))
            if total < FLOOR:
                require(site[1:3] == EXCLUDE, 'additional unsupported page')
                violations.append((ordinal, name, total))
        if site[1:3] != EXCLUDE:
            yield compact(site), matrices
    require(violations == [(5436, 'TCC_REQ', 140158)], 'different exclusion evidence')


def describe(records):
    """The P1 scorer indexes per-role anchors by position. Bind an isolated dense schedule, not new mathematics."""
    verified('tools/chanphase/phase.py', run.FIRST)
    spec = importlib.util.spec_from_file_location('p10_restricted', ROOT / 'tools/chanphase/phase.py')
    subset = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(subset)
    original = [(ordinal, site) for ordinal, site in enumerate(phase.sites(), 1) if site[1:3] != EXCLUDE]
    schedule = tuple(compact(site) for _, site in original)
    subset.sites = lambda: schedule
    subset.PAGES = phase.PAGES | {'C': 127}
    subset.ORIGINS = tuple((role, page) for role, count in subset.PAGES.items() for page in range(count))
    require(len(schedule) == 5804 and tuple(site[1:3] for site in schedule if site[0] == 'origin') == subset.ORIGINS,
            'anchor order')
    result = subset.score(retained(records))
    require(result['totals']['challenge'] == 41888 and result['totals']['anchor_recheck'] == 2504
            and len(phase.ORIGINS) == 256 and len(phase.sites()) == 5824, 'changed support')
    source = []
    for error in result['first_errors']:
        ordinal, site = original[error['ordinal'] - 1]
        source.append(error | dict(ordinal=ordinal, page=site[2]))
    return dict(scorer={key: result[key] for key in ('by_role', 'totals', 'minima', 'first_errors',
                                                    'minimum_distinct_labels')}, original_first_errors=source)


def once(pin):
    run.revision(pin)
    git('merge-base', '--is-ancestor', P13, pin)
    verified('tools/chanphase/descriptive.py', pin)
    design = plan()
    require(encode(design) == verified(PLAN, pin) and not (ROOT / RESULT).exists(), 'unpublished or repeated look')
    record = fenced.receipt(invalid.PIN, invalid.TICKET, invalid.RAW)
    source = dict(commit=pin, path=PLAN, sha256=sha(encode(design)))
    write(run.DATA / 'p10-descriptive-opened.json', source)
    output = dict(name=NAME, restriction=source, eligible_for_pricing=False, permits_next_design=False,
                  limit=design['limit'], **describe(phase.decode(record['pmc'])))
    write(ROOT / RESULT, output)
    print(encode(output).decode('ascii'))


if __name__ == '__main__':
    if sys.argv[1:] == ['register']:
        write(ROOT / PLAN, plan())
    elif len(sys.argv) == 3 and sys.argv[1] == 'once':
        once(sys.argv[2])
    else:
        raise SystemExit(__doc__)
