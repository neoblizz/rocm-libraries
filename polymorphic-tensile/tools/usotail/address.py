"""Usage: usotail.design imports launch, placement, and rebind for the TT natural/padded intervention."""

from collections import Counter
from functools import lru_cache
from math import ceil, log
import struct

from usotail.frame import bound_launch, check, sha


PADS = (0, 64)
SLICES, DOMAINS = 16, 8
ALIGNMENT, BASE_B = 2**28, 2**27
MARGIN = log(1.05)


def pitches(cols, depth, pad):
    return depth + pad, cols + (2 * pad if cols % 128 == 64 else pad)


def launch(row, kernel, pad):
    args = bound_launch(row, kernel)
    rows, cols, depth = args[:3]
    check(row['arch'] == 'gfx942' and type(pad) is int and pad in PADS and depth == 2048,
          'not a TT intervention')
    lda, ldb = pitches(cols, depth, pad)
    size = kernel['recipe']['size']
    check(lda % size['grvwA'] == ldb % size['grvwB'] == 0, 'unaligned pitch')
    for arm in (12, 13):
        image = bytearray.fromhex(args[arm])
        check(struct.unpack_from('<4I', image, 48) == (depth, rows * depth, cols, depth * cols),
              'unexpected natural TT strides')
        struct.pack_into('<4I', image, 48, lda, rows * lda, ldb, depth * ldb)
        args[arm] = image.hex()
    return args


def rebind(gate, args):
    check(gate['slots'] == [] and len(gate['outputs']) == 8, 'not a gate')
    parts = []
    for pattern in ('exact', 'rows', 'cols', 'general'):
        for arm in (0, 1):
            if pattern == 'exact':
                parts.append(args[12 + arm])
            parts.append(gate['outputs'][f'{pattern}:{arm}'][2])
    return gate | {'identity': sha(''.join(parts).encode('ascii'))}


def tile(rank, grid_m, grid_n, wgm):
    total = grid_m * grid_n
    check(0 <= rank < total <= 304 and wgm > 0, 'only single-round positive-WGM TT')
    per_domain, _ = divmod(total, DOMAINS)
    serial = rank if rank >= per_domain * DOMAINS else rank // DOMAINS + (rank % DOMAINS) * per_domain
    slab, offset = divmod(serial, wgm * grid_m)
    width = min(wgm, grid_n - slab * wgm)
    index_m, index_n = divmod(offset, width)
    return index_m, slab * wgm + index_n


def channel(columns, address):
    check(0 <= address < ALIGNMENT and not address % 4 and len(columns) == 26, 'unmapped address')
    result = 0
    while address:
        bit = address & -address
        result ^= columns[bit.bit_length() - 3]
        address -= bit
    return result


@lru_cache(maxsize=2)
def table(columns):
    import numpy as np
    check(len(columns) == 26 and all(type(entry) is int and 0 <= entry < SLICES for entry in columns), 'channel map')
    check(not any(columns[:4]), 'sub-sector mapping is outside this model')
    values = np.zeros(ALIGNMENT // 64, dtype=np.uint8)
    for index, mask in enumerate(columns[4:]):
        stride = 1 << index
        values[stride:2 * stride] = values[:stride] ^ mask
    return values


@lru_cache(maxsize=32768)
def counts(base, stride, height, width, columns):
    import numpy as np
    check(base % 64 == stride % 64 == width % 64 == 0 and base + stride * (height - 1) + width <= ALIGNMENT,
          'misaligned transaction')
    index = (base // 64 + np.arange(height)[:, None] * (stride // 64) + np.arange(width // 64))
    values = np.bincount(table(columns)[index].ravel(), minlength=SLICES)
    return Counter(dict(enumerate(values.tolist())))


def placement(row, kernel, pad, columns):
    args = launch(row, kernel, pad)
    rows, cols, depth = args[:3]
    lda, _, ldb, _ = struct.unpack_from('<4I', bytes.fromhex(args[12]), 48)
    size = kernel['recipe']['size']
    shape = row['cell']
    step = shape['DU']
    grid_m, grid_n = ceil(rows / shape['MT0']), ceil(cols / shape['MT1'])
    check(step in (64, 128) and grid_m * grid_n == row['grid'] and args[11] >> 22 == 304
          and args[11] >> 16 & 63 == DOMAINS and args[8] >> 29 == 1, 'unsupported packet placement')
    count, shift = (args[8] >> 16) & 255, (args[8] >> 24) & 31
    while count > (depth // step) >> shift:
        count //= 2
    check(count > 1 and count & (count - 1) == 0, 'bad mask')
    vectors = tuple(size[name] for name in ('grvwA', 'grvwB'))
    check(all(64 % (2 * vector) == 0 for vector in vectors), 'partial read vector')
    check(rows * lda * 2 <= BASE_B and depth * ldb * 2 <= ALIGNMENT - BASE_B, 'overlapping inputs')
    visits = set()
    domains = []
    for domain in range(DOMAINS):
        starts = Counter()
        shares = [Counter(), Counter()]
        groups = bytes_a = bytes_b = 0
        for rank in range(domain, row['grid'], DOMAINS):
            index_m, index_n = tile(rank, grid_m, grid_n, args[11] & 65535)
            visits.add((index_m, index_n))
            valid_m = min(shape['MT0'], rows - index_m * shape['MT0'])
            valid_n = min(shape['MT1'], cols - index_n * shape['MT1'])
            check(valid_m % SLICES == 0 and valid_n % vectors[1] == 0 and step % vectors[0] == 0,
                  'invalid edge geometry')
            start = (index_n & (count - 1)) * (step << shift)
            check(start in row['placement']['starts'], 'K start disagrees with registration')
            groups += 1
            starts[start] += valid_m
            for histogram, first in zip(shares, (start, 0)):
                base_a = 2 * (index_m * shape['MT0'] * lda + first)
                base_b = BASE_B + 2 * (first * ldb + index_n * shape['MT1'])
                histogram.update(counts(base_a, 2 * lda, valid_m, 2 * step, tuple(columns)))
                histogram.update(counts(base_b, 2 * ldb, step, 2 * valid_n, tuple(columns)))
            bytes_a += 2 * step * valid_m
            bytes_b += 2 * step * valid_n
        check(all(64 * sum(hist.values()) == bytes_a + bytes_b for hist in shares), 'unaligned tile')
        effective = [sum(hist.values())**2 / sum(value**2 for value in hist.values()) for hist in shares]
        load = [SLICES * max(hist.values()) / sum(hist.values()) for hist in shares]
        domains.append(dict(groups=groups, bytes_a=bytes_a, bytes_b=bytes_b, distinct=len(starts),
                            off=load[0], on=load[1], effective=effective))
    check(visits == {(index_m, index_n) for index_m in range(grid_m) for index_n in range(grid_n)}, 'non-bijection')
    total = sum(item['bytes_a'] + item['bytes_b'] for item in domains)
    off, on = [max(item[arm] for item in domains) for arm in ('off', 'on')]
    check(1 <= off <= SLICES and 1 <= on <= SLICES, 'channel estimate')
    alternative = [max(SLICES / item['effective'][arm] for item in domains) for arm in range(2)]
    return dict(lda=lda, ldb=ldb, step=step, grvw=list(vectors), domains=domains,
                channels=SLICES, off=off, on=on, slowdown=on / off, size_biased=alternative,
                extra_bytes=2 * ((lda - depth) * rows + (ldb - cols) * depth), touched_input_bytes=total * (depth // step))


def interaction(natural, padded):
    main = log(natural['on'] / padded['on'])
    contrast = log(natural['on'] / natural['off']) - log(padded['on'] / padded['off'])
    return dict(main=main, contrast=contrast, eligible=main >= MARGIN and contrast >= MARGIN)
