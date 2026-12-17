"""Usage: PYTHONPATH=tools python3 -B -m gfx1201_axis.score [--partial] [--logs [--write]]. No GPU."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
import io
import json
import math
import re

from gfx1201_axis.frame import DATA, INVENTORY, OUT, SAMPLE, SESSION, forecast, line, stratum
from gfx1201_axis.worker import AMENDMENT, FREEZE, HEX, LEDGER, WARNING, classify, decode, load, termination
from graph_origami.evidence import encode, require, sha


DRIVER = OUT / 'driver.json'
DRIVER_SHA256 = 'a7a5f6a01fa1a154cbbe5d8224487da89c214bd7aa505e0796396aa325474fba'
RECEIPTS = OUT / 'receipts.jsonl'
STEERING_SHA256 = 'c2861dc15d71bbd2f515848c3d31c9dc25b1c7f503e28513a687a191b3eac5fb'


def check_receipt(case, result, payload):
    require(sha(payload) == result['log_sha256'], 'log digest mismatch')
    stdout, stderr = payload.split(b'\nSTDERR\n')
    checked = dict(decode(case, stdout.decode('ascii')), stderr=termination(stderr))
    require(all(result[key] == value for key, value in checked.items()), 'receipt mismatch')
    return line(dict(id=case['id'], stdout=stdout.decode('ascii')))


def audit(cases, records, logs, partial):
    freeze = json.loads(FREEZE.read_bytes())
    amendment = json.loads(AMENDMENT.read_bytes())
    require(freeze['sample_sha256'] == sha(SAMPLE.read_bytes())
            and freeze['inventory_sha256'] == sha(INVENTORY.read_bytes())
            and amendment['freeze_sha256'] == sha(FREEZE.read_bytes())
            and sha(DRIVER.read_bytes()) == DRIVER_SHA256
            and json.loads(DRIVER.read_bytes())['freeze_sha256'] == amendment['freeze_sha256']
            and amendment['warning_sha256'] == sha(WARNING), 'registration drift')
    prefix = b''.join(LEDGER.read_bytes().splitlines(keepends=True)[:3])
    require(amendment['invalid_prefix_sha256'] == sha(prefix), 'refused prefix changed')
    require(len(cases) == json.loads(INVENTORY.read_bytes())['sampled'] == 1300, 'frame length')
    require(sum(case['dest'] == 'f32' and case['starts'] >= 2 for case in cases[3:]) == 391,
            'changed driver forecast population')
    require(3 <= len(records) <= len(cases) and (partial or len(cases) == len(records)), 'incomplete ledger')
    for key in ('id', 'solution_index', 'uid', 'symbol'):
        require(len({case[key] for case in cases}) == len(cases), 'nonunique ' + key)
    saved = iter(load(RECEIPTS)) if not (partial or logs) else None
    receipts = []
    last = datetime.fromisoformat(freeze['frozen_at']).timestamp()
    for position, (case, result) in enumerate(zip(cases, records)):
        if position == 3:
            last = max(last, datetime.fromisoformat(amendment['frozen_at']).timestamp(),
                       datetime.fromisoformat('2026-12-17T10:17:09-08:00').timestamp())
        require(case['id'] == f'g{position:04d}' and all(case[key] == result[key] for key in ('id', 'uid', 'solution_index')),
                'nonmatching result')
        require(all(case[key] == value for key, value in forecast(case).items()), 'graph drift')
        require(result['t0'] + 1e-5 >= last and 0 < result['dt'] < 100 and math.isfinite(result['t0']), 'wall time')
        last = result['t0'] + result['dt']
        require(re.fullmatch(HEX, result['log_sha256']), 'missing receipt digest')
        status = result['status']
        if position < 3:
            require(status == 'invalid' and result['reason'] == 'diagnostic on stderr', 'unexpected prefix')
        if status == 'ok':
            require(result['stderr'] in ('empty', 'two_signals') and result['driver'] > 0 and result['runtime'] > 0,
                    'launch metadata')
            require(120 <= result['packet_bytes'] <= 256 and result['packet_bytes'] % 4 == 0
                    and 0 <= result['traversal'] < 2**32, 'bad packet size or traversal')
            require(all(result[key] == value for key, value in classify(case, result['differences']).items()),
                    'incorrect score')
        else:
            require(not {'differences', 'axis_ok', 'axis_exact', 'uso1_ok', 'observed'}.intersection(result),
                    'refusal scored')
            if status == 'different_incumbent':
                require(any(case[key] != result['picked_' + name] for key, name in
                            [('solution_index', 'index'), ('symbol', 'symbol'), ('uid', 'uid')]), 'not a mismatch')
            else:
                require(status == 'invalid' and result['reason'], 'unclassified failure')
        if status == 'ok' and (logs or saved is not None):
            if logs:
                payload = (DATA / 'logs' / case['id']).read_bytes()
            else:
                entry = next(saved, {})
                require(entry.get('id') == case['id'], 'missing or misordered receipt')
                stderr = WARNING if result['stderr'] == 'two_signals' else b''
                payload = entry['stdout'].encode('ascii') + b'\nSTDERR\n' + stderr
            receipts.append(check_receipt(case, result, payload))
        elif logs:
            payload = (DATA / 'logs' / case['id']).read_bytes()
            require(sha(payload) == result['log_sha256'], 'log digest mismatch')
            if status == 'different_incumbent':
                require(b'REJECT OFF pick mismatch\n' in payload and b'GATE ' not in payload, 'unexpected dispatch')
    require(saved is None or next(saved, None) is None, 'extra receipt')
    return ''.join(receipts).encode('ascii')


def rate(numerator, denominator):
    return round(100 * numerator / denominator, 3) if denominator else None


def tally(rows):
    good = [(case, result) for case, result in rows if result['status'] == 'ok']
    count = len(good)
    protected = [(result, axis) for case, result in good for axis in case['prediction']['axis_su_on']]
    clean_axes = sum(result['observed']['su_on_' + axis] == 'pass' for result, axis in protected)
    off_ok = sum(result['axis_ok'] for case, result in good)
    exact = sum(result['axis_exact'] for case, result in good)
    uso1 = sum(result['uso1_ok'] for case, result in good)
    active = [(case, result) for case, result in good if case['starts'] >= 2]
    driver_breaks = sum(result['observed'][('su_on_rows', 'su_on_cols')[case['sum']]] == 'FAIL'
                        for case, result in active)
    seconds = sum(result['dt'] for case, result in rows)
    return dict(attempted=len(rows), valid=count,
                invalid=sum(result['status'] == 'invalid' for case, result in rows),
                different_pick=sum(result['status'] == 'different_incumbent' for case, result in rows),
                protected_axes=len(protected), passing_axes=clean_axes, protected_pct=rate(clean_axes, len(protected)),
                off_ok=off_ok, off_pct=rate(off_ok, count), exact=exact, exact_pct=rate(exact, count),
                uso1_both=uso1, uso1_pct=rate(uso1, count),
                active=len(active), driver_breaks=driver_breaks, driver_break_pct=rate(driver_breaks, len(active)),
                off_row_fail=sum(result['observed']['su_on_rows'] == 'FAIL' for case, result in good),
                off_col_fail=sum(result['observed']['su_on_cols'] == 'FAIL' for case, result in good),
                uso1_row_fail=sum(result['observed']['uso1_rows'] == 'FAIL' for case, result in good),
                uso1_col_fail=sum(result['observed']['uso1_cols'] == 'FAIL' for case, result in good),
                worker_s=round(seconds, 6), valid_per_worker_hour=round(count * 3600 / seconds, 1) if seconds else None)


def group(rows, key):
    groups = defaultdict(list)
    for case, result in rows:
        groups[key(case)].append((case, result))
    return {name: tally(groups[name]) for name in sorted(groups)}


def driver_test(rows, registration=DRIVER_SHA256):
    active = tally([(case, result) for case, result in rows if case['dest'] == 'f32' and case['starts'] >= 2])
    breaks, total = active['driver_breaks'], active['valid']
    return dict(registered_sha256=registration, attempted=active['attempted'], valid=total,
                breaks=breaks, break_pct=rate(breaks, total), meets_95pct=total > 0 and 100 * breaks >= 95 * total)


def cross_arch(rows):
    active = [(case, result) for case, result in rows if case['dest'] == 'f32' and case['starts'] >= 2]
    frozen = '2026-12-17T10:28:36-08:00'
    committed = '2026-12-17T10:29:02-08:00'
    cutoff = datetime.fromisoformat(frozen).timestamp()
    commit_time = datetime.fromisoformat(committed).timestamp()
    return dict(source='5ec8ac6967c:orchestration/libsample/wave2/freeze.json:cross_arch',
                frozen_at=frozen, committed_at=committed, full=driver_test(active, STEERING_SHA256),
                outside_s1=[case['id'] for case, result in active if case['id'] < 'g0003'],
                refused=[case['id'] for case, result in active if result['status'] != 'ok'],
                finished_before_freeze=sum(result['t0'] + result['dt'] < cutoff for case, result in active),
                straddled_freeze=[case['id'] for case, result in active
                                  if result['t0'] < cutoff <= result['t0'] + result['dt']],
                unlaunched_at_freeze=driver_test([(case, result) for case, result in active
                                                  if result['t0'] >= cutoff], STEERING_SHA256),
                unlaunched_at_commit=driver_test([(case, result) for case, result in active
                                                  if result['t0'] >= commit_time], STEERING_SHA256))


def exact_misses(rows):
    held = {dest: [] for dest in ('f16', 'bf16', 'f32')}
    other = []
    for case, result in rows:
        if result['status'] != 'ok' or result['axis_exact']:
            continue
        if case['starts'] >= 2 and all(result['observed'][key] == 'pass' for key in ('su_on_rows', 'su_on_cols')):
            held[case['dest']].append(case['id'])
        else:
            other.append(case['id'])
    return dict(at_risk_driver_held=held, other=other)


def guard_sensitivity(rows, events):
    busy = set()
    for event in events:
        if event.get('kind') != 'libsample_gfx1201_guard' or event.get('session') != SESSION:
            continue
        batch = {case['id'] for case, result in rows if event['first'] <= case['id'] <= event['last']}
        require(event['preflight'] == 'idle' and event['postflight'] == 'busy' and event['lock_exit'] == 3
                and {event['first'], event['last']} <= batch and len(batch) <= 24 and not busy & batch,
                'inconsistent postflight range')
        busy.update(batch)
    kept = [(case, result) for case, result in rows if case['id'] not in busy]
    return dict(busy_postflight_ids=sorted(busy), excluding_busy=tally(kept),
                driver_excluding_busy=driver_test([(case, result) for case, result in rows[3:] if case['id'] not in busy]))


def report(rows):
    valid = [(case, result) for case, result in rows if result['status'] == 'ok']
    wall = rows[-1][1]['t0'] + rows[-1][1]['dt'] - rows[0][1]['t0']
    failures = [case['id'] for case, result in valid if not result['axis_ok'] or not result['uso1_ok']]
    issues = {result['id']: result.get('reason', result['status']) for case, result in rows if result['status'] != 'ok'}
    return dict(attempts_sha256=sha(LEDGER.read_bytes()), freeze_sha256=sha(FREEZE.read_bytes()),
                amendment_sha256=sha(AMENDMENT.read_bytes()), overall=tally(rows),
                driver_forecast=driver_test(rows[3:]), cross_arch=cross_arch(rows),
                exact_misses=exact_misses(rows), first_600_misses=exact_misses(rows[:600]),
                guard_sensitivity=guard_sensitivity(rows, load(LEDGER.with_name('ledger.jsonl'))),
                runtime_uids=len({case['uid'] for case, result in valid}),
                runtime_symbols=len({case['symbol'] for case, result in valid}),
                macro_tiles=len({tuple(case['mt'][:2]) for case, result in valid}),
                tiles=len({tuple(case['mt']) for case, result in valid}),
                valid_strata=len({stratum(case) for case, result in valid}),
                wall_s=round(wall, 6), valid_per_wall_hour=round(len(valid) * 3600 / wall, 1),
                gate_failures=failures, unscored=issues,
                diagnostics=Counter(result['stderr'] for case, result in valid),
                device=sorted({(result['runtime'], result['driver'], result['clock_khz']) for case, result in valid}),
                by_layout=group(rows, lambda case: '/'.join((case['dtype'], case['layout']))),
                by_type_layout=group(rows, lambda case: '/'.join((case['dtype'], case['dest'], case['layout']))),
                by_size=group(rows, lambda case: case['size_class']),
                by_protected=group(rows, lambda case: '+'.join(case['prediction']['axis_su_on'])),
                by_layout_driver=group(rows, lambda case: case['layout'] + '/' + 'MN'[case['sum']]),
                by_prior=group(rows, lambda case: '+'.join(case['prior_uid_or_symbol']) or 'no UID/symbol hit'),
                by_precision_start=group(rows, lambda case: ('f32' if case['dest'] == 'f32' else '16bit')
                                         + ('/active' if case['starts'] >= 2 else '/single')),
                by_dtype_dest_start=group(rows, lambda case: '/'.join((case['dtype'], case['dest'],
                                                                     'active' if case['starts'] > 1 else 'single'))))


def strata_csv(rows):
    output = io.StringIO()
    fields = ['dtype', 'dest', 'layout', 'size_class', 'mt0', 'mt1', 'du', *tally([])]
    writer = csv.writer(output, lineterminator='\n')
    writer.writerow(fields)
    for (dtype, dest, layout, size_class, tile), stats in group(rows, stratum).items():
        writer.writerow([dtype, dest, layout, size_class, *tile, *stats.values()])
    return output.getvalue().encode()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--partial', action='store_true')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--logs', action='store_true')
    args = parser.parse_args()
    require(not args.write or args.logs and not args.partial, 'publication requires complete original logs')
    cases, records = load(SAMPLE), load(LEDGER)
    receipts = audit(cases, records, args.logs, args.partial)
    rows = list(zip(cases, records))
    result = report(rows)
    print(result['overall'])
    print('unique valid UIDs', result['runtime_uids'], 'symbols', result['runtime_symbols'],
          'gross kernels/hour', result['valid_per_wall_hour'], 'failed gates', result['gate_failures'][:10])
    if not args.partial:
        result['receipts_sha256'] = sha(receipts)
        for name, content in [(RECEIPTS.name, receipts), ('summary.json', encode(result)), ('strata.csv', strata_csv(rows))]:
            path = OUT / name
            if args.write:
                path.write_bytes(content)
            require(path.read_bytes() == content, 'stale score: ' + name)
