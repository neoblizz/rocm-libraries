#!/usr/bin/env python3
"""Usage: bash tools/add11/cpu.sh fp8 (masked CPU parity on exposed X1 proof additions only)."""

from collections import Counter
from contextlib import contextmanager
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from add11 import adapter
from ga3_10 import forecast
from graph_origami.evidence import ROOT, git, parse, require


COVER = 'eb6dd5f09ef1ef92f92b3bc212d7a718612eb33a'


@contextmanager
def interface():
    git('merge-base', '--is-ancestor', COVER, 'origin/pt/codex-cover11')
    with TemporaryDirectory() as folder:
        package = Path(folder) / 'cover11'
        package.mkdir()
        for module in ('census', 'inventory', 'releases', 'wire', 'price'):
            code = subprocess.check_output(['git', 'show', f'{COVER}:polymorphic-tensile/tools/cover11/{module}.py'],
                                           cwd=ROOT)
            (package / (module + '.py')).write_bytes(code)
        sys.path.insert(0, folder)
        try:
            from cover11 import price, wire
            require(Path(price.__file__).parent == package == Path(wire.__file__).parent, 'unexpected peer code')
            yield price, wire
        finally:
            sys.path.remove(folder)


def additions(frame, images):
    selected = [row for row in frame['rows'] if (row['natural'], row['parts']) == (1, 2)]
    return dict(frame, rows=selected), {row['id']: images[row['id']] for row in selected}


def parity(frame, images, peer):
    require(peer.METHODS == [*adapter.NAMES, 'zero'], 'changed FNUZ reference')
    parent, profile = forecast.model()
    reference, _ = peer.price(frame, images, parent, profile)
    reasons = {case: item['native_fallback'] for case, item in reference.items() if item['native_fallback']}
    return reference, reasons


def rehearse():
    counts = Counter()
    with interface() as (peer, wire):
        for group in ('x1a', 'x1b'):
            prefix = f'{COVER}:polymorphic-tensile/graph/cover11/{group}-'
            frame = parse(subprocess.check_output(['git', 'show', prefix + 'plan.json'], cwd=ROOT))
            text = subprocess.check_output(['git', 'show', prefix + 'packets.tsv'], cwd=ROOT, text=True)
            require(frame['schema'] == 'cover11/proof/1', 'not an exposed proof')
            frame, images = additions(frame, wire.bind(frame, text))
            if not images:
                continue
            reference, reasons = parity(frame, images, peer)
            for row, cycles, _ in adapter.evaluate(frame, images, reasons):
                require(cycles == reference[row['id']]['cycles'], 'different scalar endpoint')
                counts[(row['ga'], row['cell']['dtype'], row['cell']['dtypeB'])] += 1
    print('typed proof comparator parity', counts)


if __name__ == '__main__':
    rehearse()
