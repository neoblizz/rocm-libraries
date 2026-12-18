#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m xcov11.proof plan|jobs x3fa [--only Single] [--write]."""

from unittest.mock import patch

from cover11 import proof
from graph_origami.evidence import parse, require, sha
from perfwave9 import schedule
from xcov11 import census, inventory, releases, wire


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
