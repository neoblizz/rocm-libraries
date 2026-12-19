"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/sweep12p/test_d32.py"""

from datetime import datetime, timezone
import json

import pytest

from sweep12p.d32 import STARTS, windows
from sweep12p.receipt import check_priority, handoff


def stamp(second):
    return datetime.fromtimestamp(second, timezone.utc).isoformat()


@pytest.mark.parametrize('code', [0, 124])
def test_h1_priority(code):
    lines = [f'exit={code} local={stamp(100)}', 'timing 268..272', f'pool={stamp(47)}', 'no-HOLD', '272']
    message, _ = handoff(lines)
    assert stamp(100) in message and stamp(47) in message
    now = datetime.fromisoformat(stamp(461))
    check_priority(lines, message, now)
    with pytest.raises(ValueError, match='six minutes'):
        check_priority(lines, message, datetime.fromisoformat(stamp(460)))
    with pytest.raises(ValueError, match='publish'):
        check_priority(lines, 'E1b running', now)
    with pytest.raises(ValueError):
        handoff([*lines[:2], 'pool-unreachable'])


def test_physical_brackets(tmp_path):
    for first in STARTS:
        stop = first + (8 if first < 16 else 4)
        for side, instant in [('before', first), ('after', stop - 1)]:
            item = dict(sku='M3000100', power_cap_w=[750] * 8, time=stamp(instant), clocks='GPU[0]')
            (tmp_path / f'{side}-{first}.json').write_text(json.dumps(item))
    records = [dict(index=index, start=stamp(index), slots=[], end=stamp(index + .9)) for index in range(272)]
    assert len(windows(tmp_path, records)) == 66
    records[19]['end'] = stamp(20)
    with pytest.raises(ValueError, match='physical'):
        windows(tmp_path, records)
    records[19]['end'] = stamp(19.9)
    (tmp_path / 'after-16.json').unlink()
    with pytest.raises(ValueError, match='window set'):
        windows(tmp_path, records)
