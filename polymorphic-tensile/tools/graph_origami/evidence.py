"""Usage: shared by tools/origami_eval.py; content-addressed inputs, never a timing cache."""

import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'graph/origami'
BASE = 'e10dc9621408af189cd337e3bd4980067c103ba5'
FRAME = 'graph/eval/graph-mag2-split.csv'
REGISTRY = 'graph/eval/graph-mag2-sets.json'
MEASUREMENTS = 'graph/measurements.csv'
STRUCT = 'graph/codex-struct/panel.json'
M4 = 'data/graph_mag2_m4_set_gfx1201.csv'
GRAPH = 'graph/graph-v2.json'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT.parent).decode().strip()


def verified(path, revision=BASE):
    """Check the bytes being consumed against the pinned Git blob, including sparse logic."""
    file = ROOT / path
    raw = file.read_bytes()
    name = file.relative_to(ROOT.parent).as_posix()
    blob = hashlib.sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest()
    require(blob == git('rev-parse', f'{revision}:{name}'), f'{name} differs from {revision}')
    return raw


def unique(items):
    pairs = list(items)
    result = dict(pairs)
    require(len(result) == len(pairs), 'duplicate key')
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_number)


def reject_number(value):
    raise ValueError(f'non-finite JSON number: {value}')


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def csv_rows(data, fields=None):
    reader = csv.DictReader(io.StringIO(data.decode(), newline=''), strict=True)
    header = reader.fieldnames
    require(header and len(header) == len(set(header)), 'missing/duplicate CSV column')
    keys = fields or header
    require(set(keys) <= set(header), f'missing CSV columns {set(keys) - set(header)}')
    for row in reader:
        require(None not in row and None not in row.values(), f'bad CSV row {reader.line_num}')
        yield {key: row[key] for key in keys}


def publish(path, data, write):
    if write:
        require(not path.exists(), f'refusing to overwrite {path.name}')
        path.write_bytes(data)
    else:
        require(path.read_bytes() == data, f'does not reproduce {path.name}')
    print(sha(data), path.relative_to(ROOT))
