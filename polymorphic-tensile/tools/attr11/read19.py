#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.read19 [--write] [--ledger] [--cached] [--partial]."""

from attr11 import read
from attr11.released import T19_PIN
from attr11.suite19 import DATA, FROZEN, OUT, PANELS, TAG, subset
from graph_origami.evidence import parse, require
from perfwave9 import trace
from perfwave9.worker import digest


def cutoff(folder, record):
    """Reject the entire timed-out release. Never open or score its case measurements."""
    ledger = folder / 'ledger.jsonl'
    require(record['run'] == 'L8A-R-0000-0448-1' and (folder / 'failed').exists()
            and record['worker_sha256'] == 'b9a2ff7dab2af198becc3e5ca511284525ce612c94df6cb4767d6c866ff3da79'
            and digest(ledger) == '8e86443134eb9c42268e56b63be49c0c193adb3b912399450c49442b9f79e084',
            'unregistered failed release')
    start = parse((folder / 'start.json').read_bytes())
    end = parse((folder / 'end.json').read_bytes())
    trace.metadata([start['before'], end['after']])
    exits = [row for row in map(parse, ledger.read_bytes().splitlines()) if row['kind'] == 'timed-exit']
    elapsed = read.reader.stamps(end['ended']) - read.reader.stamps(start['started'])
    require(start['commit'] == T19_PIN and start['freeze'] == digest(FROZEN) and start['experiment'] == TAG
            and start['jobs'] == 448 and start['gpus'] == list(range(8)) and 0 < elapsed < 300
            and end['codes'] == [item['returncode'] for item in exits] == [1] * 8, 'cutoff receipt drift')
    return dict(released=True, refused='worker cutoff; no measurements used', accepted=0,
                elapsed_s=elapsed, lane_seconds=8 * elapsed, release=parse((folder / 'release.json').read_bytes()),
                unscored_receipts=len(list(folder.glob('*-pw11-*/receipt.json'))))


if __name__ == '__main__':
    counts = {key: size for key, (_, _, size) in PANELS.items()}
    read.main(read.Series(DATA, OUT, FROZEN, T19_PIN, T19_PIN, TAG, counts, subset, cutoff), __doc__)
