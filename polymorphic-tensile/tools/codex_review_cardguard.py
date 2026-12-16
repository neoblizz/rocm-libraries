#!/usr/bin/env python3
"""Usage: codex_review_cardguard.py 4b7f69db69d. CPU-only malformed-table controls on a trusted revision."""

import argparse
from contextlib import redirect_stderr, redirect_stdout
import csv
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
from pathlib import Path
import sys
from unittest.mock import patch

from codex_review_corefolds import load
from codex_review_graphrows import Snapshot
from codex_review_queue import require


def faults(records):
    first, second = [index for index, row in enumerate(records) if row['usable'] == '1'][:2]
    rejected = next(index for index, row in enumerate(records) if row['usable'] == '0')
    require(records[first]['mid'] == 'm8919c08dd6', 'control MID')
    yield 'deleted-row', records[:first] + records[first + 1:]
    yield 'duplicate-overwrite', [records[second] if pos == first else row for pos, row in enumerate(records)]
    yield 'missing-gated-column', [{key: value for key, value in row.items() if key != 'loco_gated_structure_pct'}
                                   for row in records]
    swapped = list(records)
    for source, target in [(first, second), (second, first)]:
        swapped[source] = dict(records[source], mid=records[target]['mid'])
    yield 'swapped-mids', swapped
    for label, position, field, value in [
        ('missing-quote', first, 'loco_structure_pct', ''), ('inactive', first, 'usable', '0'),
        ('reactivated', rejected, 'usable', '1'), ('bad-number', first, 'loco_structure_pct', 'nan'),
        ('zero-time', first, 'loco_structure_pct', '-100'), ('wrong-outcome', first, 'meas_pct', '92'),
        ('wrong-edit', first, 'edit_id', 'sk_sk3'), ('wrong-source', first, 'source', 'other.csv:4'),
        ('wrong-family', first, 'family', 'streamk+ws'), ('wrong-N', first, 'N', '8192'),
    ]:
        require(records[position][field] != value, label)
        changed = list(records)
        changed[position] = records[position] | {field: value}
        yield label, changed


def run(snapshot, core):
    graph = Path(core.GRAPH_DIR)
    graph.mkdir(parents=True, exist_ok=True)
    measurements = graph / 'measurements.csv'
    measurements.write_text(snapshot.text('graph/measurements.csv'))
    file = graph / 'eval/predictions.csv'
    file.parent.mkdir(exist_ok=True)
    script = Path(core.HERE) / 'graph_core_scoreboard.py'
    script.write_text(snapshot.text('tools/graph_core_scoreboard.py'))
    spec = spec_from_file_location('checked_scoreboard', script)
    reader = module_from_spec(spec)
    spec.loader.exec_module(reader)

    def call(rows):
        with file.open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        output = StringIO()
        with patch.object(sys, 'argv', [str(script), '--pred', str(file)]), redirect_stdout(output), redirect_stderr(StringIO()):
            try:
                status = reader.main()
            except SystemExit as error:
                status = error.code
            except (ValueError, KeyError, ArithmeticError):
                return None
        return output.getvalue() if status == 0 else None

    records = list(snapshot.csv('graph/eval/predictions.csv').values())
    positive = call(records)
    require(positive and '893' in positive, 'intact control')
    accepted = []
    for count, (label, damaged) in enumerate(faults(records), 1):
        result = call(damaged)
        if result is not None:
            accepted.append(label)
    require(call(records) == positive, 'restored control')
    print('intact/restored pass; accepted', len(accepted), '/', count, accepted)
    return int(bool(accepted))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    source = Snapshot(parser.parse_args().revision)
    with load(source) as model:
        raise SystemExit(run(source, model))
