#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m chanphase.support [--write]. CPU-only coverage diagnostic."""

import sys
from collections import Counter, defaultdict

from chanphase import phase, run
from chanphase.exposure import phase_six
from chanphase.readout import REGISTRATION
from graph_origami.evidence import ROOT, encode, publish, require, sha, verified


def rank(values):
    basis = {}
    for value in values:
        while value:
            pivot = value.bit_length()
            if pivot not in basis:
                basis[pivot] = value
                break
            value ^= basis[pivot]
    return len(basis)


def document():
    design = run.plan()
    require(verified(run.PLAN, REGISTRATION) == encode(design) and not design['incumbent_keys'],
            'only the kernel-independent reader')
    _, exclusions = phase_six()
    challenges = defaultdict(set)
    for _, role, page, within in phase.sites():
        if within:
            challenges[role, page].add(within)
    require(set(challenges) == set(phase.ORIGINS), 'untested page')
    ranks = Counter(rank(values) for values in challenges.values())
    same = [key for key, offsets in challenges.items() if all((offset >> 8 ^ offset >> 17) & 1 == 0
                                                             for offset in offsets)]
    return dict(registration=REGISTRATION, plan_sha256=sha(encode(design)),
                incumbent_keys=design['incumbent_keys'], exposure=exclusions,
                challenges=sum(map(len, challenges.values())),
                rank_all_pages=rank(set.union(*challenges.values())),
                page_rank_histogram={str(key): value for key, value in ranks.items()},
                pages_with_bits_8_and_17_equal=len(same),
                limit='Assumes common low-bit masks. Coverage and a pass would not identify independent page hashes.')


if __name__ == '__main__':
    require(sys.argv[1:] in ([], ['--write']), __doc__)
    summary = document()
    publish(ROOT / run.FOLDER / 'reader-support.json', encode(summary), '--write' in sys.argv)
    print(summary['page_rank_histogram'], summary['pages_with_bits_8_and_17_equal'], summary['rank_all_pages'])
