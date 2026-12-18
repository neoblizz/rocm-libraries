#!/usr/bin/env python3
"""Usage: from tcov11.wire import bind, command, pack_input, receipt (unchanged scalar ABI)."""

from unittest.mock import patch

from cover11 import wire as parent
from cover11.wire import command as command
from graph_origami.evidence import ROOT, require
from tcov11 import releases


def extension(frame):
    require({row['release'] for row in frame['rows']} == {'TypeTNExplicit'} and parent.abi(frame) == 'abi1',
            'not an X4t release')
    return 'x4t'


def abi(frame):
    extension(frame)
    return parent.abi(frame)


def pack_input(frame):
    extension(frame)
    return parent.pack_input(frame)


def bind(frame, text):
    extension(frame)
    for row in frame['rows']:
        cell = row['cell']
        kernel = frame['kernels'][row['uid']]
        require((cell['dtype'], cell['dtypeB'], row['out'], row['layout']) == ('fp8', 'bf8', 'bf16', 'TN')
                and row['code'] == kernel['abi']['code'] and row['macro'] == kernel['macro']
                and kernel['recipe']['types']['mi'] == 'Float8_fnuz',
                'non-X4t packet')
    return parent.bind(frame, text)


def receipt(frame, text, log):
    extension(frame)
    with patch.object(parent, 'ROOT', ROOT), patch.object(parent.releases, 'folder', releases.folder):
        return parent.receipt(frame, text, log)
