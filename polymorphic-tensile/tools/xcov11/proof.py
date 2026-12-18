#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m xcov11.proof plan|jobs x3fa [--only Single] [--write]."""

import re
from unittest.mock import patch

from cover11 import proof
from ga3_10.roster import blob
from graph_origami.evidence import git, parse, require, sha
from perfwave9 import schedule
from perfwave9.panel import IDENTITY
from xcov11 import census, inventory, releases, wire


def no_hits(rows, panel):
    for key in (*IDENTITY, 'code'):
        earlier = {row[key] for row in panel if key in row}
        require(earlier and earlier.isdisjoint(row[key] for row in rows), 'open panel hit or missing ' + key)


def check_open(tag):
    frame = parse((census.OUT / (tag + '-plan.json')).read_bytes())
    pin = git('rev-parse', 'origin/pt/codex-eval11')
    names = set(git('ls-tree', '--name-only', pin + ':polymorphic-tensile/graph/eval11').splitlines())
    checked = []
    for name in sorted(names):
        if re.fullmatch('l[0-9]+-plan.json', name) and name.replace('plan', 'reveal') not in names:
            plan = parse(blob('graph/eval11/' + name, pin))
            no_hits(frame['rows'], plan['rows'])
            checked.append(plan['cohort'])
    print('open pool plans', pin, checked, 'no hits')


def check_packets(frame, raw, build, local, pool):
    require(raw == local == pool and sha(raw) == build['packets_sha256'], 'pinned CPU/pool packets differ')
    folders = {name: releases.folder(name) for name in frame['releases']}
    helpers = schedule.helpers(frame, raw.decode('ascii'), releases=folders)
    require(helpers == build['helpers'], 'helper receipt differs')


def recheck(tag):
    frame = parse((census.OUT / (tag + '-plan.json')).read_bytes())
    jobs = parse((census.OUT / (tag + '-jobs.json')).read_bytes())
    raw = (census.OUT / (tag + '-packets.tsv')).read_bytes()
    with patch.multiple(proof, census=census, releases=releases, wire=wire):
        local = proof.cpu_pack(frame)
    check_packets(frame, raw, jobs['build'], local, (census.DATA / (tag + '.tsv')).read_bytes())
    log = census.DATA / ('pool-' + wire.abi(frame) + '.log')
    require(jobs['build'] == wire.receipt(frame, raw.decode('ascii'), log), 'changed pool build')


if __name__ == '__main__':
    with patch.multiple(proof, census=census, inventory=inventory, releases=releases, wire=wire):
        proof.main()
