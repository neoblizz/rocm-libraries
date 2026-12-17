"""Usage: split8.trace.verify(frame, row, record). Pure CPU validation of the locked probe transcript."""

from functools import lru_cache
import hashlib
import struct

from graph_origami.evidence import require, sha
from split8.protocol import packet, uid_number
from splitcost.trace import Transcript
from splitx.trace import exact_digest


@lru_cache(maxsize=None)
def product(rows, cols, depth, dtype):
    if dtype == 'bf16':
        return exact_digest(rows, cols, depth)
    require(dtype == 'f16', 'unexpected output type')
    count = 1 << (depth.bit_length() - 1)
    columns = []
    for col in range(1, 6):
        pattern = struct.pack('<7e', *(row * col * count / 512 for row in range(1, 8)))
        columns.append((pattern * ((rows + 6) // 7))[:2 * rows])
    digest = hashlib.sha256()
    for _ in range(cols // 5):
        digest.update(b''.join(columns))
    digest.update(b''.join(columns[:cols % 5]))
    return digest.hexdigest()


def dispatch(stream, frame, row, edit, post):
    name, groups, width, raw = packet(frame, row, edit, post)
    symbol = sha(name.encode()) if post else name
    stream.take(f'KERNEL {edit} {post} {symbol} {len(raw)} {groups} {width}')
    words = struct.unpack(f'<{len(raw) // 4}I', raw)
    stream.take(f'PACK {edit} {post} {sha(raw)} ' + ' '.join(map(str, words)))


def verify(frame, row, record):
    lines = record['stdout']
    require(record['id'] == row['id'] and record['rc'] in (0, 1) and lines
            and sha(('\n'.join(lines) + '\n').encode()) == record['stdout_sha256']
            and record['stderr_sha256'] == sha(b''), 'incomplete transcript or stderr')
    stream = Transcript(lines)
    runtime, driver, clock = map(int, stream.match(r'DEVICE gfx942 304 ([1-9]\d*) ([1-9]\d*) ([1-9]\d*)'))
    device = dict(arch='gfx942', cus=304, runtime=runtime, driver=driver, clock_khz=clock)
    if record['rc']:
        require(lines[-1].startswith('REJECT ') and not any(line.startswith(('SLOT ', 'END ')) for line in lines),
                'refusal after timing')
        return dict(device=device, refusal=lines[-1][7:])
    for arm in range(2):
        for tag in ('OFF', 'PICK', 'BIND'):
            stream.take(f"{tag} {arm} {row['index']} {uid_number(row['uid'])} {row['symbol']}")
        stream.take(f"SPACE {arm} {arm * row['padded']}")
    cell = row['cell']
    rows, cols = cell['M'], cell['N']
    reference = product(rows, cols, cell['K'], cell['dtype'])
    for pattern, extent in (('exact', 1), ('rows', rows), ('cols', cols)):
        for arm in range(2):
            if pattern == 'exact':
                for post in range(arm + 1):
                    dispatch(stream, frame, row, arm, post)
            outputs = []
            for trial in range(2):
                nonzero, digest = stream.match(rf'GATE {pattern} {arm} {trial} ([1-9]\d*) 0 ([a-f0-9]{{64}})')
                require(int(nonzero) <= rows * cols and int(nonzero) % extent == 0, 'invalid axis count')
                if pattern == 'exact':
                    require(int(nonzero) == rows * cols and digest == reference, 'incorrect product')
                outputs.append((nonzero, digest))
            require(outputs[0] == outputs[1], 'bitwise replay mismatch')
    counts, blocks, host = [7, 7], [], []
    for block in range(8):
        values = [[], []]
        for slot in range(4):
            arm = int(slot in (1, 2)) ^ (block % 2)
            counts[arm] += 52
            prefix = f'SLOT {block} {slot} {arm} 48 {counts[arm]} {arm * counts[arm]}'
            event_us, host_us = stream.timing(prefix)
            values[arm].append(event_us)
            host.append(host_us / event_us)
        blocks.append(values)
    stream.take('END 839 0 839 839')
    stream.finish()
    return dict(device=device, refusal=None, blocks=blocks, host=host)
