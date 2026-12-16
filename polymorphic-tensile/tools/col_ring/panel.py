"""Usage: imported by generate.py, run.py and report.py. Frozen gfx1201 panel."""

from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import struct


HOME = Path.home()
BUILD = Path(os.environ.get('COL_BUILD_ROOT', HOME / 'pt-build/codex-col-parity'))
DATA = Path(os.environ.get('COL_DATA_ROOT', HOME / 'pt-data/codex-col-parity'))
TOOLS = Path(__file__).resolve().parent
SHIPPED = HOME / 'pt-build/gfx1201/release/Tensile'
ARMS = 'ACNR'
FILLS = ('exact', 'columns', 'general')
SCOPED = {1514: 13, 7886: 52, 9468: 91, 10132: 365, 10475: 708, 10555: 788}
RECORD = TOOLS.parents[1] / 'data/codex_col_ring_gfx1201.json'


def ensure(condition, message):
    if not condition:
        raise ValueError(message)


def digest(payload):
    return sha256(payload).hexdigest()


@dataclass(frozen=True)
class Pin:
    uid: int
    source: int
    symbol: str
    dtype: str
    height: int
    width: int
    depth: int
    instructions: int


PINS = {
    1514: Pin(497460179227107863, 13, 'bb5c56f54b50e0f5c7980be48ad0ff2425081a833515258185424f6315084445', 'bb', 64, 64, 128, 122),
    7886: Pin(497459763579087223, 13, '07c7bdc7cc8549fecf99c8ce7e4070a53e8c62b7eded622c3e3a34857bdec9b0', 'fb', 64, 64, 128, 122),
    9468: Pin(497459868911618024, 13, '9da55dc095a93497a347fbf890685daa082f1aa04c64de2d54b0d7b4017fb35e', 'ff', 64, 64, 128, 122),
    10132: Pin(366143595750346751, 248, 'f54a9d29e400c28619b7af73f075d7f6f93e43dce639e805c331948ba7fa34b0', 'hh', 128, 128, 32, 110),
    10475: Pin(366143595458132998, 591, 'c5473801e001671914e287744b3d5bec5ebcb941e47068e19eb77c7e48d87314', 'hh', 64, 128, 64, 130),
    10555: Pin(366143595390346780, 671, 'ab463087cc2ddf1ea05045d7e27a6178fe164c73cf559fa0eefb5f256f7d0403', 'hh', 128, 256, 32, 94),
}


@dataclass(frozen=True)
class Cell:
    index: int
    rows: int
    columns: int
    depth: int
    launches: int
    prior: float

    @property
    def pin(self):
        return PINS[self.index]

    @property
    def groups(self):
        return self.rows // self.pin.height * (self.columns // self.pin.width)

    @property
    def threads(self):
        return 256 if self.index == 10555 else 128

    @property
    def locks(self):
        return 5 if self.index == 10475 else 3

    @property
    def period(self):
        return self.depth * (2 if self.pin.dtype == 'hh' else 1)

    def predict(self):
        steps = self.depth // self.pin.depth
        prefetch = 1 if self.index == 10555 else 2
        saving = 7 / self.pin.instructions * (1 - prefetch / steps)
        return -100 * saving, self.prior - (100 + self.prior) * saving

    def packet(self, arm):
        ensure(arm in tuple(ARMS), 'arm')
        shift = 2 if self.pin.depth == 32 else 1
        mapping = int(arm in 'AN' and self.index != 10475)
        word = 1 | (32 << 16) | (shift << 24) | (mapping << 29)
        prefix = struct.pack('<8I16x4Iff16x4I', 1, word, 0x08010008, self.groups,
                             self.rows, self.columns, 1, self.depth, self.depth, 0, self.depth, 0,
                             2**-10, 0, self.rows, 0, self.rows, 0)
        return prefix + bytes(100 if self.index == 10555 else 104)


CELLS = {
    'bb512': Cell(1514, 1024, 512, 4096, 64, 1.134),
    'fb512': Cell(7886, 1024, 512, 4096, 64, 1.089),
    'ff512': Cell(9468, 1024, 512, 4096, 64, 1.692),
    'kv2048': Cell(10132, 1024, 2048, 4096, 12, 8.272),
    'kv8192': Cell(10132, 1024, 8192, 4096, 4, 6.847),
    'q512': Cell(10555, 4096, 512, 4096, 12, 3.220),
    'gate512': Cell(10555, 14336, 512, 4096, 4, -1.570),
    'bigq512': Cell(10555, 8192, 512, 8192, 4, 6.550),
    'biggate512': Cell(10555, 28672, 512, 8192, 2, 11.810),
    'gate128': Cell(10475, 14336, 128, 4096, 12, 0.000),
}


def schedule(chunk):
    for local in range(8):
        rotation = local // 2
        first = ARMS[rotation:] + ARMS[:rotation]
        if local % 2:
            first = first[::-1]
        for position, arm in enumerate(first + first[::-1]):
            yield 8 * chunk + local, position, arm
