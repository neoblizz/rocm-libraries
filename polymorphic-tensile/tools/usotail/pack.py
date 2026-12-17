"""Usage: usotail.reader and usotail.pmc import pack/unpack on the original profiler bytes."""

from base64 import b64decode, b64encode
import zlib

from guard import check, sha


def pack(path):
    check(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1, 'irregular counter output')
    raw = path.read_bytes()
    return dict(sha256=sha(raw), size=len(raw), data=b64encode(zlib.compress(raw, 9)).decode('ascii'))


def unpack(record):
    check(set(record) == {'sha256', 'size', 'data'} and type(record['size']) is int
          and 0 < record['size'] < 16 * 2**20, 'counter fields')
    compressed = b64decode(record['data'], validate=True)
    stream = zlib.decompressobj()
    raw = stream.decompress(compressed, record['size'] + 1)
    check(stream.eof and not stream.unused_data and not stream.unconsumed_tail
          and record['size'] == len(raw) and sha(raw) == record['sha256']
          and b64encode(compressed).decode('ascii') == record['data'], 'damaged counter output')
    return raw.decode('ascii')
