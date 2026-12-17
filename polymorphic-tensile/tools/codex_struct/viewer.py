#!/usr/bin/env python3
"""Usage: python3 tools/codex_struct/viewer.py [--browser] [--keep] — original viewer and marked preview."""

import argparse
from html import escape
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import diagnostics
import integration
import model
import topology
from panel import DATA, MAG, blob, digest, require


VIZ = Path('tools/graph_viz')
FILES = ('generate.py', 'replay.py', 'check_browser.py', 'p3_record.py', 'evidence.sha256',
         'viewer.html', 'viewer.css', 'viewer.js', 'details.js', 'diagram.js')


def stage(folder):
    def copy(name):
        path = folder / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(blob(MAG, name))

    for module in ('tools/graph_core_ingest.py', 'tools/graph_core_records.py'):
        copy(module)
    for name in FILES:
        copy(VIZ / name)
    for line in (folder / VIZ / 'evidence.sha256').read_text().splitlines():
        expected, name = line.split('  ')
        require(name.startswith('graph/') and '..' not in Path(name).parts, 'bad viewer evidence path')
        copy(name)
        require(digest((folder / name).read_bytes()) == expected, 'unbound viewer data')
    sys.path.insert(0, str(folder / VIZ))
    import generate
    require(Path(generate.__file__) == folder / VIZ / 'generate.py' and
            Path(generate.core.__file__) == folder / topology.CORE, 'wrong viewer or evaluator')
    return generate


def preview(generator, payload, frozen, trials, raw):
    overlay = integration.validate_extension(raw, frozen)
    require(overlay['schema'] == generator.V2 and payload['base']['schema'] == 2 and
            overlay['overlay_of'] == payload['graph']['overlay_of'], 'incorrect base or schema')
    nodes, edges = generator.check_graph(overlay, payload['base']['nodes'])
    require(not edges.intersection(generator.ids(payload['base']['edges'], 'base edge')), 'overlapping edge ids')
    for field in ('nodes', 'edges'):
        base = generator.ids(payload['graph'][field], field)
        extra = generator.ids(frozen['overlay'][field], field)
        require(not base & extra and base | extra == generator.ids(overlay[field], field), 'unexpected addition')
    for key, row in frozen['predictions'].items():
        generator.check_links(dict(node_ids=list(row['arms'][0]['units_us']), edge_ids=row['edge_ids']),
                              nodes, edges, key)
    hashes = dict(payload['sha256'], **{'extended.json (map only)': digest(raw)})
    page = generator.render(dict(payload, graph=overlay, sha256=hashes))
    title = '<small>TensileLite</small><h1>Optimization graph</h1>'
    guide = '<h2>Reading the graph</h2>'
    require(page.count(title) == page.count(guide) == 1, 'cannot label the research preview')
    rows = ''.join(f'<tr><td>{escape(key)}</td><td>{row["index"]}</td>'
                   f'<td>{row["prices"]["model"]:+.3f}</td><td>{row["measured_delta"]:+.3f}</td></tr>'
                   for key, row in trials['edits'].items())
    explanation = ('<h2>Rejected hypotheses · map only</h2><p>Apply edit and Recovery patterns retain the '
                   'original graph-core snapshot. The six added mechanisms are not active prices. '
                   'No dispatch changes. The table shows the rejected forecasts vs their own triggers, '
                   'not versus shipped. Positive latency percent is slower.</p>'
                   '<table><thead><tr><th>Case</th><th>Pin</th><th>Prediction %</th><th>Measured %</th>'
                   f'</tr></thead><tbody>{rows}</tbody></table>')
    return page.replace(title, '<small>Map only · see ?</small><h1>Rejected hypotheses</h1>').replace(
        guide, explanation + guide)


def browser_check(folder, page):
    checker = folder / VIZ / 'check_browser.py'
    require('--disable-gpu' in checker.read_text() and 'offline=True' in checker.read_text(), 'not CPU-only')
    subprocess.run([sys.executable, '-B', checker, page], cwd=folder, check=True, timeout=180)


def render(browser, keep):
    frozen, trials, primary = diagnostics.verified()
    require(not any(entry['passes'] for entry in primary['decision'].values()), 'not a rejected preview')
    DATA.mkdir(parents=True, exist_ok=True)
    with topology.snapshot() as (core, folder, hashes), TemporaryDirectory(dir=DATA) as output:
        generator = stage(folder)
        payload = generator.build_payload()
        require(payload['sha256']['graph-v2.json'] == hashes[topology.OVERLAY] and
                payload['evaluator'] == hashes[topology.CORE], 'viewer input drift')
        page = Path(output) / 'graph.html'
        page.write_text(generator.render(payload))
        print('Original graph-core snapshot:', len(payload['cases']), 'cases,', len(payload['patterns']), 'patterns')
        if browser:
            browser_check(folder, page)
        model.extend(core, folder, frozen['overlay'])
        raw = (folder / 'extended.json').read_bytes()
        page.write_text(preview(generator, payload, frozen, trials, raw))
        print('Rejected map preview:', len(frozen['overlay']['nodes']), 'added nodes,',
              len(frozen['overlay']['edges']), 'added edges; unchanged historical cases')
        if browser:
            (folder / topology.OVERLAY).write_bytes(raw)
            browser_check(folder, page)
        if keep:
            page.replace(DATA / 'structural-preview.html')
            print('Private preview: ~/pt-data/codex-struct/structural-preview.html')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser', action='store_true', help='also run both offline Chromium smoke checks')
    parser.add_argument('--keep', action='store_true', help='retain the marked preview in session scratch')
    args = parser.parse_args()
    render(args.browser, args.keep)
