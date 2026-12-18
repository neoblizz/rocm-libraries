"""Usage: shared L15 constants for attr11.{plan27,run27,read27,score27}."""

from pathlib import Path

from graph_origami.evidence import ROOT, require


DATA = Path.home() / 'pt-data/codex-attr11/t27'
PROGRAM = DATA / 'v1'
OUT = ROOT / 'graph/attr11/t27'
FROZEN = ROOT / 'graph/edits/codex-attr11-t27-forecast.json'
OBSERVED = ROOT / 'graph/edits/codex-attr11-t27-observed.json'
TAG = 'attr11t27'
PANELS = {'L15P': ('parallel', 168), 'L15T': ('tree', 88)}
PASSES = 'CRW'
REVEAL = 'e60b0636fd55f01f596d373dba540f6cc88badce'
PROJECTION = '64281460328d6e569fa99af57f236e425ae0a200'
ADMISSION = '08307130c5ad137eb05a2705084809f0f0543816'


def subset(data, mode):
    group, kind, begin, end = mode.split('-')
    require(group in PANELS and kind in PASSES and len(kind) == 1, 'outside T27')
    reduction, size = PANELS[group]
    require(int(begin) == 0 and int(end) == size == len(data['order']) == len(data['jobs'])
            and set(data['order']) == data['jobs'].keys() and group == data['panel']
            and all(job['kind'] == reduction for job in data['jobs'].values()), 'wrong reduction or partial range')
    return {case: data['jobs'][case] for case in data['order']}
