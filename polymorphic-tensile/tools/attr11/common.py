"""Usage: imported by attr11.plan, attr11.run and the CPU readers."""

from pathlib import Path

from add11 import capture
from ga3_10 import clock_run
from graph_origami.evidence import ROOT, parse, require, sha
from perfwave9.worker import POOL, PTQ, digest


DATA = Path.home() / 'pt-data/codex-attr11'
PROGRAM = DATA / 'v1'
OUT = ROOT / 'graph/attr11'
FROZEN = ROOT / 'graph/edits/codex-attr11-forecast.json'
ADD = '068b9378bfcca3bc74a5a42a818a71aad8e4965e'
COVER = '701bd89a9fe2c90054dde0fc244939180c2b51e8'
FIRST = '5ec8553579562f15231aded461b031db57b116c9'
SECOND = 'b05982c6137e70973a2b60c4a26848ababe3a61f'
PANELS = {'L4': 2000, 'A': 310, 'L5': 2000, 'L6': 1893, 'L3': 2000}
TCP = capture.METRICS[:5]
METRICS = {
    'R': TCP + ['TCC_EA0_RDREQ_sum', 'TCC_BUBBLE_sum', 'TCC_EA0_RDREQ_32B_sum', 'TCC_EA0_WRREQ_sum'],
    'W': TCP + ['TCC_HIT_sum', 'TCC_MISS_sum', 'TCC_EA0_WRREQ_sum', 'TCC_EA0_WRREQ_64B_sum'],
    'C': list(clock_run.METRICS),
}
LIMIT = 56


def staged():
    paths = [PTQ, POOL, ROOT / 'tools/graph_origami/evidence.py', ROOT / 'tools/perfwave9/worker.py',
             ROOT / 'tools/ga3_10/clock_run.py', ROOT / 'tools/attr11/common.py', ROOT / 'tools/attr11/run.py']
    return {str(path.relative_to(ROOT)): digest(path) for path in paths}


def order(prices):
    cases = sorted(prices, key=lambda case: sha(('attr11/' + case).encode()))
    first = {}
    for case in cases:
        row = prices[case]
        first.setdefault((row['ga'], row['natural'] == 1), case)
    return list(first.values()) + [case for case in cases if case not in first.values()]


def subset(data, mode):
    panel, kind, begin, end = mode.split('-')
    require(panel in PANELS and kind in METRICS and (panel != 'L3' or kind == 'C'), 'outside T1')
    low, high = int(begin), int(end)
    require(0 <= low < high <= PANELS[panel] == len(data['jobs']) == len(set(data['order']))
            and data['panel'] == panel and set(data['order']) == data['jobs'].keys(), 'unregistered range')
    return {case: data['jobs'][case] for case in data['order'][low:high]}


def predictions(panel):
    path = OUT / f'{panel.lower()}-predicted.jsonl'
    require(digest(path) == parse(FROZEN.read_bytes())['predicted_delta'][panel]['sha256'], 'changed forecast')
    return {row['case']: row for row in map(parse, path.read_bytes().splitlines())}
