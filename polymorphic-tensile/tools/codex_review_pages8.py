#!/usr/bin/env python3
"""Usage: tools/codex_review_pages8.py. Independently reconstruct the registered MI300X page test."""

from collections import Counter, defaultdict

from codex_review_channels7 import DEVICE, METRICS, offsets
from codex_review_exposure8 import BASE, blob, encode, git, parse, pin, require, sha


REGISTRATION = '6dc7bf9ac42'
TARGET = 'codex-chanphase'
DIRECTORY = 'graph/origami/chanphase/'
PAGE = 2**21


def program():
    regions = [(role, number) for role, length in zip('ABC', (64, 64, 128), strict=True)
               for number in range(length)]
    anchors = [(role, page, 0) for role, page in regions]
    sites = anchors.copy()
    for pool in range(2):
        for address in offsets():
            offset = address + pool * (256 << 20)
            region, within = divmod(offset, 128 << 20)
            sites.append(('ABCC'[region], *divmod(within + (128 << 20 if region == 3 else 0), PAGE)))
    for number, (role, page) in enumerate(regions):
        origin = ((5 * number + 17) % 32) * 4096 + 172
        sites.extend((role, page, origin + lane * 131328) for lane in range(16))
        sites.append((role, page, PAGE - 4))
    return sites + anchors


def rank(words):
    pivots = {}
    for word in words:
        while word:
            high = word.bit_length()
            if high not in pivots:
                pivots[high] = word
                break
            word ^= pivots[high]
    return len(pivots)


def relative(offset):
    folded = ((offset >> 8) ^ (offset >> 15)) & 15
    return folded ^ ((folded & 8) >> 1)


def registration():
    commit = pin(REGISTRATION, TARGET)
    raw = blob(commit, DIRECTORY + 'reader.json')
    doc = parse(raw)
    graph = parse(blob(commit, 'graph/edits/codex-chanphase-reader.json'))
    require(graph['evidence'] == dict(path=DIRECTORY + 'reader.json', sha256=sha(raw))
            and graph['predicted_delta']['time'] is graph['measured_delta'] is None
            and graph['predicted_delta']['wrong_challenge_labels'] == graph['predicted_delta']['wrong_anchor_rechecks'] == 0,
            'wrong graph or forecast')
    calibration = doc['calibration']
    git('merge-base', '--is-ancestor', calibration['commit'], BASE)
    old = blob(calibration['commit'], 'graph/origami/usotail/reader-result.json')
    require(sha(old) == calibration['sha256'] and calibration['xor'] == [relative(4 << bit) for bit in range(19)]
            == parse(old)['rule']['diagnostics']['xor_hypothesis'][:19], 'wrong masks')
    sites = program()
    challenge = [site for site in sites if site[2]]
    digest = sha(''.join('%s %d %d\n' % site for site in sites).encode())
    require(doc['program'] == digest and doc['sites'] == len(sites) == 5824
            and len(challenge) == len(set(challenge)) == 5254 and len(sites) * 512 < 2**32
            and doc['metrics'] == list(METRICS) and doc['grid'] == [304, 64] and doc['repeat'] == 512
            and doc['allocation'] == DEVICE and doc['incumbent_keys'] == [] and doc['page_bytes'] == PAGE,
            'schedule, tags or device')
    pages = defaultdict(set)
    for role, page, offset in challenge:
        require(0 < offset < PAGE and offset % 4 == 0, 'bad offset')
        pages[role, page].add(offset)
    require(len(pages) == 256 and all(len(set(map(relative, words))) == 16 for words in pages.values()),
            'incomplete predicted labels')
    return dict(sites=len(sites), program=digest, labels=len(challenge) * 8,
                checks=(len(sites) - len(challenge) - len(pages)) * 8,
                page_ranks=Counter(map(rank, pages.values())),
                equal_8_17=sum(all(not ((word >> 8 ^ word >> 17) & 1) for word in words) for words in pages.values()))


if __name__ == '__main__':
    print(encode(registration()).decode(), end='')
