"""Usage: tools/cover11/cpu.sh python3 -B -m cov12b.odd_control register|request|recheck [--preview|--write]."""

import argparse
import fcntl
import os
import sys

from cov12b import aux_control, census, checks, control, odd, odd_scan, odd_service, route
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save


SERVICE = 'ed29bd021eafedf052070ce0259de204a207fc9c'
PLAN = census.OUT / 'b9g-plan.json'
PACKETS = census.OUT / 'b9g-packets.tsv'
JOBS = census.OUT / 'b9g-jobs.json'
GATE = census.OUT / 'b9g-gate.json'
EDIT = checks.EDIT / 'codex-cov12b-b9g.json'


def screen():
    raw = verified(odd_service.SCREEN, SERVICE)
    report = parse(raw)
    require(sha(raw) == aux_control.seal(odd_service.EDIT, SERVICE)['screen'] and not report['registration']
            and report['inputs'] == odd_service.inputs() and report['preflight']['d27']['flags'] == {'11111': 8},
            'different odd service cut')
    return report


def register(revisions):
    report = screen()
    blocked, entries, closure = route.closure(revisions)
    closure['plus_offers'] = odd_service.reserve(blocked, entries)
    closure['before_control'] = odd_service.selection(report['diagnostic'], blocked, entries)
    frame = odd_scan.subset(report['diagnostic'], odd.CONTROL)
    closure['joint'] = route.confirm(frame, blocked, entries)
    raw, cut = odd_scan.packets(frame)
    case, = cut['packet_hashes']
    require(cut['packet_hashes'][case] == report['preflight']['packet_hashes'][case]
            and cut['interface'] == report['preflight']['interface'] and case == 'cov12b-97bd4a8561144462',
            'not the original public TN control')
    inputs = dict(pin=SERVICE, service=sha(verified(odd_service.EDIT, SERVICE)), screen=sha(compact(report)),
                  control=sha((checks.TOOLS / 'odd_control.py').read_bytes()), model=report['inputs']['model'])
    return dict(frame, schema='cov12b/exposed/1', cohort='B9G', inputs=inputs, closure=closure,
                preflight=cut, packets=sha(raw), role='One Half B gradient TN K=511 public control. Permanent exclusion; untimed.')


def registered(revision):
    raw = verified(PLAN, revision)
    frame = parse(raw)
    original = odd_scan.subset(screen()['diagnostic'], odd.CONTROL)
    require(all(frame[key] == value for key, value in original.items()) and frame['inputs']['pin'] == SERVICE
            and frame['inputs']['control'] == sha((checks.TOOLS / 'odd_control.py').read_bytes()), 'different B9 registration')
    return frame, sha(raw)


def recheck(revisions):
    frame, digest = registered(revisions[checks.OWNER])
    blocked, entries, closure = route.closure(revisions, {str(PLAN.relative_to(ROOT.parent)): digest})
    closure['plus_offers'] = odd_service.reserve(blocked, entries)
    closure['joint'] = route.confirm(frame, blocked, entries)
    closure['with_offer'] = odd_service.selection(screen()['diagnostic'], blocked, entries)
    return closure


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('step', choices=['register', 'recheck', 'request'])
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument('--preview', action='store_true')
    mode.add_argument('--write', action='store_true')
    args = cli.parse_args()
    if args.step == 'request':
        sys.stdout.buffer.write(odd.pack_input(registered(checks.tips()[checks.OWNER])[0]))
    elif args.step == 'recheck':
        sys.stdout.buffer.write(compact(recheck(checks.tips())))
    else:
        if args.write:
            require(os.path.samefile(8, control.LOCK), 'D18 lock on fd 8 required')
            fcntl.flock(8, fcntl.LOCK_EX | fcntl.LOCK_NB)
            require(git('rev-parse', 'HEAD') == checks.tips()[checks.OWNER], 'not at remote tip')
        tips = checks.tips() if args.preview or args.write else parse(PLAN.read_bytes())['closure']['tips']
        result = register(tips)
        data = compact(result)
        if not args.preview:
            save(PLAN, data, args.write)
        print(sha(data), result['closure']['closed'], result['closure']['before_control'], result['preflight']['d27']['flags'])
