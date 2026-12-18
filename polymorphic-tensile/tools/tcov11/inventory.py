#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m tcov11.inventory x4t. Bind the original table to its ELF."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from codex_review_library import unbundle
from cover11 import inventory as parent
from graph_origami.evidence import require, sha
from perfwave9 import inventory
from tcov11 import census, releases


CACHE = census.DATA / 'index'


def tables(names):
    return inventory.tables({name: releases.folder(name) for name in names})


def load(job):
    return inventory.load(job, cache_root=CACHE)


def validate(problem):
    operands = ('Float8_fnuz', 'BFloat8_fnuz')
    require(parent.types(problem) == ('fp8', 'bf8', 'bf16') and problem['computeType'] == 'Float'
            and (problem['aType'], problem['bType']) == operands
            and (problem['computeInputTypeA'], problem['computeInputTypeB']) == operands
            and problem['transA'] and not problem['transB'] and problem['stridedBatched']
            and problem['highPrecisionAccumulate'] and problem['activationComputeDataType'] == 'Float'
            and not any(problem[key] for key in ('groupedGemm', 'useGradient', 'useE', 'useScaleCD', 'outputAmaxD',
                                                'swizzleTensorA', 'swizzleTensorB', 'sparse'))
            and problem['biasSrcWhiteList'] == [3] and problem['biasDataTypeWhiteList'] == ['Float', 'BFloat16'],
            'different serialized X4t contract')


def text_index(path):
    with TemporaryDirectory() as scratch:
        bodies = unbundle(path, 942, Path(scratch))
    return {symbol: (sha(content), sha(content.rstrip(b'\0'))) for symbol, content in bodies.items()}


def schedule(item, blocked):
    if blocked and item['abi']['code'] in blocked.get('code', ()):
        return 'exposed'
    return parent.schedule(item, blocked)


def candidate(shape, kernel, blocked):
    reason, row = parent.candidate(shape, kernel, blocked)
    if row is not None:
        row['code'] = kernel['abi']['code']
    return reason, row


def index_table(job):
    name, folder, prefix = job
    group = releases.groups(releases.extension(name))
    table = inventory.read(folder / (prefix + '.dat.zlib'))
    validate(table['solutions'][0]['problemType'])
    original = inventory.object_table

    def images(path, arch):
        result = original(path, arch)
        texts = text_index(path)
        require(result.keys() == texts.keys(), 'symbol mismatch')
        for symbol, image in result.items():
            padded, code = texts[symbol]
            require(image['body'] == padded, 'different function extent')
            image['code'] = code
        return result

    with (patch.object(parent, 'CACHE', CACHE), patch.object(parent.releases, 'groups', return_value=group),
          patch.object(inventory, 'object_table', images)):
        result = parent.index_table(job)
    header, kernels, choices = load(job)
    require(header['keys'] == len(choices) == 285319 and header['kernels'] == len(kernels) == 1001
            and header['source'] == group[name]['TN']['source'], 'wrong X4t membership')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=releases.POPULATION)
    args = parser.parse_args()
    for job in tables(releases.groups(args.target)):
        print(*index_table(job), flush=True)
