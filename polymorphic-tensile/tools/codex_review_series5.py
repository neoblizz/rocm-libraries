#!/usr/bin/env python3
"""Usage: codex_review_series5.py [--original] — verify four fetched product histories and old note anchors, CPU only."""

import argparse
from hashlib import sha256
import re

from codex_review_graphrows import Snapshot
from codex_review_pub4 import FORK, ancestor, git, history
from codex_review_queue import require


BASE = 'db6dd744142'
COMMON = '6cc68261afc'
SWIZZLE = 'cell38-dtv-swizzle'
CAP = 'col-band-cap'
START = 'uso2-start-count'
TRANSPOSE = 'col-transpose'
ORIGINAL = {
    SWIZZLE: ('387f4c285c2', '2ee83fea517', '2e641ddbc488244c23cfbfa02a67b687f985599e9790400fc9b150b0371014eb'),
    CAP: ('6a55be3ebd7', '565a7044fb6', '1a88f1c7c3bba62106aff3992f35bef1747c8bdaa783f6489f501e22a75bd7c9'),
    START: ('423a131c1c6', '2ee83fea517', 'db0f225aab33d8fc7c55a802c9706e9a4ee1bbb5abb3aaf83f6cb2dc8e3e793a'),
    TRANSPOSE: ('d0e4e4e1ab5', '5c170e12a33', '9910cadc635edf2fdfca4e3478da11b43bf1f345f080dee1c2566cd9be29f33b'),
}
PRODUCT = 'projects/hipblaslt/'
HOST = PRODUCT + 'tensilelite/src/ContractionSolution.cpp'
TEST = PRODUCT + 'tensilelite/tests/ContractionSolutionCoverage_test.cpp'
ORIGINAL_BLOBS = {
    CAP: {HOST: 'c11939e5549fcb618c142503eb9fa394fd5e12b0', TEST: 'c965cb7df77a4c4f18ddfba10fe35936a0c6ba79'},
    TRANSPOSE: {HOST: '7e1bb3b7f2bb529c11c6b8e700b0f39d38da3a89', TEST: 'a994e1d945d936f65e03ae64e20080e97de87502'},
}


def changed(before, after, *paths):
    return set(git('diff', '--name-only', '--no-renames', before, after, '--', *paths).decode().splitlines())


def blobs(revision, paths):
    result = {}
    for line in git('ls-tree', '-r', revision, '--', *sorted(paths)).decode().splitlines():
        info, path = line.split('\t')
        mode, kind, digest = info.split()
        require(mode == '100644' and kind == 'blob' and path not in result, 'not regular product source')
        result[path] = digest
    require(result.keys() == paths, 'missing product file')
    return result


def expected():
    require(ancestor(FORK, COMMON) and ancestor(COMMON, BASE) and ancestor(BASE, 'origin/polymorphic-tensile'),
            'missing reference product or research base')
    common = blobs(COMMON, changed(FORK, COMMON, PRODUCT))
    swizzle_paths = changed(COMMON, BASE, PRODUCT + 'tensilelite/tensilelite')
    swizzle = blobs(BASE, swizzle_paths)
    start = blobs(BASE, changed(FORK, BASE, PRODUCT) - swizzle_paths)
    require((len(common), len(swizzle), len(start)) == (23, 4, 24), 'unexpected research product scope')
    return {SWIZZLE: swizzle, CAP: common | ORIGINAL_BLOBS[CAP], START: start,
            TRANSPOSE: start | ORIGINAL_BLOBS[TRANSPOSE]}


def inspect_chain(tip, allowed):
    require(ancestor(FORK, tip), 'not based on fork product')
    commits = git('rev-list', '--reverse', FORK + '..' + tip).decode().splitlines()
    require(commits, 'empty series')
    previous = FORK
    for revision in commits:
        require(git('show', '-s', '--format=%P', revision).decode().strip() == previous, 'merge or wrong parent')
        paths = changed(previous, revision)
        require(paths and paths <= allowed, 'non-product, unrelated or transient file')
        message = git('show', '-s', '--format=%B', revision)
        additions = b'\n'.join(line for line in git('diff', '-U0', previous, revision).splitlines()
                               if line.startswith(b'+'))
        require(not re.search(rb'polymorphic-tensile|\bpt/(?:handoff|codex)|/home/|@[^\s]+\.com\b',
                              message + additions, re.I), 'research linkage or private marker')
        git('diff', '--check', previous, revision)
        previous = revision
    history(FORK[:11], tip)
    return commits


def inspect(original):
    expected_blobs = expected()
    chains = {}
    for name, (old, parent, note_hash) in ORIGINAL.items():
        note = 'handoff/' + ('feature-enable-p3-' if name == SWIZZLE else '') + name + '.md'
        seed = Snapshot(BASE).text(note)
        require(sha256(seed.encode()).hexdigest() == note_hash, 'wrong historical handoff')
        source = Snapshot(old if original else 'origin/pt/handoff-' + name)
        wanted = expected_blobs[name]
        if original:
            require(source.text(note) == seed and ancestor(parent, source.rev), 'wrong historical branch')
            paths = changed(parent, source.rev)
            require(paths - wanted.keys() == {'polymorphic-tensile/' + note}, 'initial research paths')
            history(parent, source.rev)
            inherited = blobs(parent, changed(FORK, parent, PRODUCT))
            wanted = inherited | wanted
        else:
            chains[name] = inspect_chain(source.rev, wanted.keys())
        require(changed(FORK, source.rev, PRODUCT) == wanted.keys(), 'wrong net scope: ' + name)
        actual = blobs(source.rev, wanted.keys())
        differences = [path for path in sorted(actual) if actual[path] != wanted[path]]
        print(name, source.rev[:11], 'vs product', len(actual), 'blob differences', differences)
        require(not differences, 'recheck any changed file and test before transferring evidence')
    if not original:
        prefix = set(chains[CAP]) & set(chains[START])
        require(prefix and not prefix & set(chains[SWIZZLE]), 'missing or mixed column prerequisite')
        require(chains[TRANSPOSE][:len(chains[START])] == chains[START] and
                len(chains[TRANSPOSE]) > len(chains[START]), 'transpose not stacked on E1g')
        shared = chains[START][len(prefix) - 1]
        require(not changed(COMMON, shared, PRODUCT), 'prerequisite differs from USO2+reset')
        print('USO2 + reset', shared[:11], 'commits per series', {key: len(value) for key, value in chains.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', action='store_true', help='historical diagnostic only, requires retired objects')
    inspect(parser.parse_args().original)
