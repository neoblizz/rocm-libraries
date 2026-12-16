"""Usage: set COL_PANEL=square for the placement panel; default is the original ring panel."""

from dataclasses import dataclass
import os

import panel


EDIT = os.environ.get('COL_PANEL', 'ring')
panel.ensure(EDIT in ('ring', 'square'), 'unknown panel')
SQUARE = EDIT == 'square'


@dataclass(frozen=True)
class SquareCell(panel.Cell):
    @property
    def band(self):
        return min(8, self.columns // self.pin.width)

    def packet(self, arm):
        packet = bytearray(super().packet(arm))
        if arm in ('C', 'R'):
            packet[6] = self.band
        return bytes(packet)


if SQUARE:
    CELLS = {name: SquareCell(cell.index, cell.rows, cell.columns, cell.depth, 2 * cell.launches, cell.prior)
             for name, cell in panel.CELLS.items() if name != 'gate128'}
    DATA = panel.DATA / EDIT
    RECORD = panel.RECORD.with_name('codex_col_square_gfx1201.json')
else:
    CELLS = panel.CELLS
    DATA = panel.DATA
    RECORD = panel.RECORD
