#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -BO -m chanphase.fence DIRECTORY (emit CPU build source)."""

from pathlib import Path
import sys

from chanphase import build, run
from graph_origami.evidence import ROOT, require, sha


HEADER = 'tools/chanphase/fence.hpp'


def source():
    original = build.source((ROOT / build.KERNEL).read_bytes())
    require(sha(original) == '51c7f4eca97ab96c5609752a635fe0b20f2a787940fbb460771689f8edce2517', 'not P5 source')
    inserts = [
        ('static FILE* logFile;', (ROOT / HEADER).read_text('ascii') + '\nstatic CallbackFence fence;\n'),
        ('        std::printf("REJECT %s',
         '        std::printf("CALLBACK %u %u %u\\n", fence.issued.load(), fence.claimed.load(), captured.load());\n'),
        ('    require(length == 256,', '    require(fence.claim(info.dispatch_id), "record identity");\n'),
        ('    ++captured;', '    require(!std::ferror(logFile) && !std::fflush(logFile), "record flush");\n'),
        ('            checked(rocprofiler_start_context(context));',
         '            require(fence.arm(ordinal, captured.load()), "record arm");\n'),
        ('            checked(rocprofiler_stop_context(context));',
         '            require(fence.wait(captured, ordinal), "record completion");\n'),
    ]
    text = original.decode('ascii')
    for marker, fragment in inserts:
        require(text.count(marker) == 1, 'ambiguous host insertion')
        text = text.replace(marker, fragment + marker)
    return text.encode('ascii')


if __name__ == '__main__':
    require(len(sys.argv) == 2, __doc__)
    target = Path(sys.argv[1])
    require(target.parent.resolve() == run.DATA.resolve(), 'private build directory required')
    code = source()
    target.mkdir(mode=0o700)
    with (target / 'frame.cpp').open('xb') as output:
        output.write(code)
    print(sha(code), 'frame.cpp')
