#!/usr/bin/env python3
"""Usage: codex_review_vizdom.py TRUSTED_VIEWER_REV [--previews] — compare displayed numbers with receipts offline."""

import argparse
from collections import Counter
import math

from playwright.sync_api import sync_playwright

from codex_review_browser3 import exercise, launch
from codex_review_corefolds import load
from codex_review_graphrows import Snapshot
from codex_review_queue import require
from codex_review_viz3 import bind, generate, parse, workspace


def map_ids(page, source, data):
    primary = source == 'core'
    graph = data['graph' if primary else 'codex']
    page.locator('#source').select_option(source)
    page.locator('#all').click()
    for kind, attr in (('nodes', 'nodeId'), ('edges', 'edgeId')):
        expected = {item['id'] for item in graph[kind]}
        if primary:
            expected.update(data['base']['nodes'] if kind == 'nodes' else [item['id'] for item in data['base']['edges']])
        actual = page.locator('#drawing .vertex' if kind == 'nodes' else '#drawing .edge').evaluate_all(
            '(items, attr) => items.map(item => item.dataset[attr])', attr)
        require(len(actual) == len(expected) and set(actual) == expected, (source, kind, 'rendered IDs'))
    page.locator('#focus').click()
    page.locator('[data-mode="patterns"]').click()
    patterns = data['patterns'] if primary else graph['patterns']
    for pattern in patterns:
        page.locator('#pattern').select_option(pattern['id'])
        require(pattern['id'] in page.locator('#inspector').inner_text(), ('pattern', pattern['id']))
    print('map IDs and pattern views', source, len(patterns))


def controls(page, data):
    map_ids(page, 'codex', data)
    map_ids(page, 'core', data)
    search = page.locator('#search')
    for node in ('StaggerU', 'WorkQueueStealing'):
        search.fill(node)
        search.press('Enter')
        require(page.locator(f'#drawing .vertex[data-node-id="{node}"]').count() == 1, node)
    for mid in ('mdb59259d62', 'example:remove-streamk', 'mf202b41990'):
        search.fill(mid)
        search.press('Enter')
        require(page.locator('#inspector').get_attribute('data-mid') == mid, ('search', mid))
    page.locator('#filter-toggle').click()
    options = page.locator('#filters select').evaluate_all('elements => elements.map(element => element.id)')
    require(set(options) == {'filter-' + key for key in ['arch', 'dtype', 'occupancy', 'depth', 'tokens', 'batch', 'band']},
            'filter set')
    page.locator('#filter-arch').select_option('gfx942')
    selected = page.locator('#cell option').evaluate_all('options => options.map(option => option.value)')
    expected = {item['row']['mid'] for item in data['cases'] if item['row']['arch'] == 'gfx942'}
    require(selected and set(selected) <= expected, 'filter leaked cases')
    page.locator('#filters button').click()
    page.locator('#filter-toggle').click()
    for op in ('remove_node', 'rewire_edge', 'add_node'):
        page.locator('#operation').select_option(op)
        edit = page.locator('#action').input_value()
        require(data['impacts'][edit]['op'] == op, ('operator', op))
    page.locator('#help').click()
    require(page.locator('#guide').is_visible(), 'guide')
    page.locator('#close').click()


def displayed(text, value, label):
    if value is None or value == '':
        require(text == 'Abstain', (label, 'expected abstention'))
        return
    require(text.endswith('%'), (label, 'units'))
    expected = float(value)
    actual = float(text[:-1])
    tolerance = abs(expected) * .005001 if 0 < abs(expected) < .0005 else .000500001
    require(math.isfinite(actual) and abs(expected - actual) <= tolerance and
            ((actual == expected == 0) or actual * expected > 0), (label, 'price', actual, expected))


def panels(page, data):
    output = page.evaluate('''() => data.cases.map(entry => {
        inspector.replaceChildren();
        editPanel(entry);
        const metrics = [...inspector.querySelectorAll('.metric')].map(box =>
            [box.firstChild.textContent, box.lastChild.textContent, box.lastChild.title]);
        const history = Object.fromEntries([...inspector.querySelectorAll(':scope > .pair')].map(box =>
            [box.firstChild.textContent, box.lastChild.textContent]));
        const text = inspector.textContent;
        return [inspector.dataset.mid, metrics, history, text.includes('No matched score.'),
                text.includes('No complete price to score.'), text.includes('Historical anchor: incumbent A')];
    })''')
    counts = Counter()
    for item, result in zip(data['cases'], output, strict=True):
        mid, metrics, historical, mismatch, no_score, different_anchor = result
        row = item['row']
        require(mid == row['mid'], 'stale case')
        queue = item['base'].get('TPS') == 'SK' and item['base'].get('WA') == 'queue'
        reference = 'Q' if queue else 'base'
        predicted = None if item['abstain'] else item['prediction']['delta_pct']
        for (title, text, raw), label, value in zip(metrics, ['Predicted', 'Measured'], [predicted, row['meas_pct']], strict=True):
            require(title == f'{label} vs {reference}', ('reference', mid))
            if value == '':
                require(text == 'None' and not raw, 'invented measurement')
            else:
                displayed(text, value, mid)
                require(not raw if value is None else raw.endswith('%') and float(raw[:-1]) == float(value), 'raw metric')
        counts['panels'] += 1
        forecast = data['held'].get(mid)
        require(no_score == bool(item['abstain']), ('abstain score', mid))
        require(mismatch == bool(forecast and not forecast['matched']), ('grid mismatch', mid))
        if not forecast or mismatch or no_score:
            require(not historical, ('unsupported history', mid))
            continue
        require(different_anchor == queue, ('unlabelled anchor', mid))
        for arm, key in [('anchored', 'Anchored'), ('structure', 'Structure only')]:
            estimate, error = historical[key].split(' · ')
            displayed(estimate, forecast[arm], mid)
            require(error.endswith(' pp error') and abs(float(error.split()[0]) - forecast[arm + '_error_pp']) <= .000500001,
                    ('error units or value', mid))
            counts['historical'] += 1
    print('rendered', dict(counts))


def menus(page, data):
    output = page.evaluate('''() => data.cases.flatMap(item => Object.values(item.menus).map(menu => {
        inspector.replaceChildren();
        recoveryMenu(menu);
        return [...inspector.querySelectorAll(':scope > .group')].map(group =>
            [...group.querySelectorAll(':scope > .pair')].filter(pair =>
                ['Time vs base','Saving vs trigger'].includes(pair.firstChild.textContent)).map(pair => pair.lastChild.textContent));
    }))''')
    records = [menu for item in data['cases'] for menu in item['menus'].values()]
    prices = 0
    for menu, fields in zip(records, output, strict=True):
        offers = menu['ranked'] + menu['patterns']
        for offer, pair in zip(offers, fields, strict=True):
            if offer.get('unpriced'):
                require(not pair, 'priced an unpriced option')
                continue
            latency, saving = pair
            displayed(latency, offer['pred_delta_vs_base_pct'], 'latency')
            displayed(saving, offer.get('recovery_ratio_pct', offer.get('pred_recovery_ratio_pct')), 'saving')
            prices += 1
    print('rendered menus', len(records), 'price and saving pairs', prices)


def previews(page, data):
    output = page.evaluate('''() => {
        const prior = state.requirement;
        const result = data.cases.flatMap(item => {
            const axes = Object.keys(item.menus);
            return (axes.length ? axes : [null]).map(axis => {
                state.requirement = axis ?? 'both';
                inspector.replaceChildren();
                editPanel(item);
                const boxes = [...inspector.querySelectorAll(':scope > .group')].filter(box =>
                    box.querySelector('.eyebrow')?.textContent === 'Top structural check');
                const previews = boxes.map(box => [box.querySelector('strong').textContent,
                    box.querySelector('.hint').textContent, [...box.querySelectorAll('.pair')].map(pair =>
                    [pair.firstChild.textContent, pair.lastChild.textContent])]);
                return [inspector.dataset.mid, axis, previews];
            });
        });
        state.requirement = prior;
        return result;
    }''')
    expected = {(item['row']['mid'], axis): item['menus'].get(axis, {}).get('ranked', [])
                for item in data['cases'] for axis in (item['menus'] or [None])}
    counts = Counter()
    for mid, axis, boxes in output:
        ranked = expected.pop((mid, axis))
        if not ranked:
            require(not boxes, (mid, axis, 'unexpected preview'))
            counts['withheld'] += 1
            continue
        (action, warning, fields), = boxes
        top = ranked[0]
        require(action == top['edit'] and warning == 'Model rank, not a verified win.', (mid, axis, 'top action'))
        counts['ranked'] += 1
        if top.get('edge'):
            (label, value), = fields
            require(label == 'Saving vs trigger', (mid, axis, 'preview units'))
            displayed(value, top['recovery_ratio_pct'], (mid, axis))
            counts['savings'] += 1
        else:
            require(not fields, (mid, axis, 'unattributed saving'))
    require(not expected and all(counts[key] for key in ('withheld', 'ranked', 'savings')), 'preview coverage')
    print('rendered previews', dict(counts))


def render(document, data, check_previews=False):
    def interact(page):
        controls(page, data)
        panels(page, data)
        menus(page, data)
        if check_previews:
            previews(page, data)

    with sync_playwright() as engine:
        browser = launch(engine)
        try:
            issues = exercise(browser, document, interact)
            require(not issues, ('browser flags', dict(issues)))
        finally:
            browser.close()
    print('offline interactions passed; no secondary resource, navigation or error flags')


def audit(snapshot, check_previews=False):
    with workspace(snapshot) as root, load(snapshot) as model:
        document = generate(root)
        data = parse(document, root)
        bind(root, data, model)
        render(document, data, check_previews)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('viewer')
    parser.add_argument('--previews', action='store_true')
    args = parser.parse_args()
    audit(Snapshot(args.viewer), args.previews)
