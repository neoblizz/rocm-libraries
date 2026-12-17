#!/usr/bin/env python3
"""Usage: codex_review_struct_replay4.py STRUCT_REV [--native] [--browser] — CPU cuts and offline viewer check."""

import argparse
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from codex_review_cross4 import read
from codex_review_d0build4 import OUTPUT, VIEWER, invoke
from codex_review_fill_guard4 import snapshot
from codex_review_id4 import near, timeline
from codex_review_mag import digest
from codex_review_pub4 import published
from codex_review_queue import require
from codex_review_struct_guard4 import FILES, MODULES
from codex_review_struct_limits4 import EXPORT, LIMITS, UPDATES
from codex_review_struct_panel4 import GRID, MAG, RESTORE, TOPOLOGY, registration
from codex_review_struct_prices4 import CUTS, arms, price
from codex_review_struct_report4 import HELD, SCORED, SCORES, holdings, native
from codex_review_struct_score4 import fill_cut, readout
from codex_review_struct_trials4 import BATCHES, FROZEN, RAW
from codex_review_viz3 import equal, parse


INTEGRATION = '2fd478bb60f'
REPLAY = 'graph/edits/codex-struct-replay.json'
DRIVER = '''
from pathlib import Path
import sys
sys.path.insert(0, 'tools/codex_struct')
import viewer
viewer.DATA = Path(sys.argv[1])
original = viewer.browser_check
def capture(directory, path):
    tag = 'preview' if '<h1>Rejected hypotheses</h1>' in path.read_text() else 'live'
    with (viewer.DATA / (tag + '.html')).open('xb') as output:
        output.write(path.read_bytes())
    original(directory, path)
viewer.browser_check = capture
viewer.render(True, False)
'''


def check(target):
    timeline(target, ((INTEGRATION, (REPLAY,)),), start=EXPORT)
    mag = published('graph-mag-2', MAG)
    raw, data, locked, controls = [read(target, path) for path in (REPLAY, HELD, FROZEN, TOPOLOGY)]
    near(raw, dict(schema='codex-struct/replay/1', source=mag.rev, inputs=controls['inputs'], edge_id=GRID,
                   forecast=published('codex-struct', RESTORE).rev, result=published('codex-struct', SCORED).rev))
    require(raw['inputs'] == controls['inputs'] and all(digest(mag, path) == value for path, value in
                                                       raw['inputs'].items()), 'input digests')
    samples, batches = readout(target)
    holdings(target, samples, batches)
    require(raw['edits'].keys() == data['edits'].keys(), 'support')
    with redirect_stdout(StringIO()):
        fill_cut(target, samples, report=raw)
    pins, cases, _ = registration(target)
    changes = {}
    for name, term in CUTS.items():
        changed = []
        for sample in samples:
            key = sample.label
            require(raw['edits'][key]['evidence'] == data['edits'][key]['evidence'], 'unbound evidence')
            levels = arms(cases[key], pins[sample.pin])
            actual = price(levels, locked['services'], omit=term)['delta_pct']
            near(actual, sample.prices[name], key + '.' + name)
            if sample.prices[name] != sample.prices['struct']:
                changed.append(key)
        changes[f'perf:{term}->TIME'] = dict(control=name, changed=changed)
    expected = dict(status='rejected; projections only', sha256=locked['extended_sha256'], schema=locked['graph_schema'],
                    nodes=89, edges=266, terminal_cuts=changes)
    require(raw['preview'] == expected, 'preview changed')
    print('paired terminal-cut CIs 28; controls', len(samples) * len(changes),
          {entry['control']: len(entry['changed']) for entry in changes.values()})


def browser(target):
    mag = published('graph-mag-2', MAG)
    paths = [RAW + batch + '-' + stage + '.txt' for batch in BATCHES for stage in ('gate', 'measure')]
    modules = [*MODULES, *['codex_struct/' + name for name in ('score', 'stats', 'diagnostics', 'integration', 'viewer')]]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with snapshot(target, (*FILES, HELD, SCORES, *paths), modules) as (root, env), TemporaryDirectory(dir=OUTPUT) as folder:
        env.pop('PYTHONPATH', None)
        (root / VIEWER).mkdir(exist_ok=True, parents=True)
        for name in ('diagram.js', 'details.js', 'viewer.js'):
            (root / VIEWER / name).write_text(mag.text(VIEWER + '/' + name))
        status, log = invoke(root, env, [sys.executable, '-B', '-c', DRIVER, folder], 'struct-browser')
        require(not status and log.count(b'No browser errors or requests outside the local document') == 2,
                'offline browser checks failed')
        original, preview = [(Path(folder) / (key + '.html')).read_bytes() for key in ('live', 'preview')]
        live, draft = [parse(page, root) for page in (original, preview)]
        locked, held = [read(target, path) for path in (FROZEN, HELD)]
        require(draft.keys() == live.keys() and len(live['cases']) == 1027 and len(live['patterns']) == 15,
                'viewer support')
        for field in set(live) - {'graph', 'sha256'}:
            equal(live[field], draft[field], field)
        equal(draft['sha256'], live['sha256'] | {'extended.json (map only)': locked['extended_sha256']}, 'digests')
        serialized = (json.dumps(draft['graph'], indent=1) + '\n').encode()
        require(sha256(serialized).hexdigest() == locked['extended_sha256'], 'not the frozen overlay')
        reverse = set()
        for field in ('edges', 'nodes'):
            union = live['graph'][field] + locked['overlay'][field]
            records = {item['id']: item for item in union}
            require(len(union) == len(records) == len(draft['graph'][field]), 'map size')
            if field == 'nodes':
                for key, item in records.items():
                    if item['kind'] == 'external' and 'referenced_by' in item:
                        links = sorted(edge['id'] for edge in draft['graph']['edges']
                                       if key in (edge['source'], edge['target']))
                        if links != item['referenced_by']:
                            reverse.add(key)
                            records[key] = item | {'referenced_by': links}
            equal(records, {item['id']: item for item in draft['graph'][field]}, field)
        require(reverse == {'archCaps.FillSlots', 'archCaps.CUCount'}, 'unexpected reverse links')
        table = re.findall(r'<tr><td>(\w+)</td><td>(\d+)</td><td>([+\-.\d]+)</td><td>([+\-.\d]+)</td></tr>',
                           preview.decode())
        expected = [(key, str(row['index']), f"{row['prices']['model']:+.3f}", f"{row['measured_delta']:+.3f}")
                    for key, row in held['edits'].items()]
        require(table == expected and b'Rejected hypotheses' not in original and b'not versus shipped' in preview,
                'preview mislabelled')
        print('two offline browser checks; 1027 cases, 15 patterns unchanged; 22 table rows bound')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--native', action='store_true')
    parser.add_argument('--browser', action='store_true')
    args = parser.parse_args()
    source = published('codex-struct', args.revision)
    check(source)
    if args.browser:
        browser(source)
    if args.native:
        native(source, {'diagnostics': (LIMITS,), 'recovery': (UPDATES,), 'integration': (REPLAY,)})
