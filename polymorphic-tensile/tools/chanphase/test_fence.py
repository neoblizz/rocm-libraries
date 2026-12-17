"""Usage: PYTHONPATH=tools:tools/demand python3 -BO -m unittest chanphase.test_fence (CPU only)."""

from functools import lru_cache
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from chanphase import build, diagnostic, fence, fenced, phase, run
from chanphase.test_phase import fixture
from graph_origami.evidence import ROOT
from usotail.pack import pack


class TestFence(unittest.TestCase):
    def test_only_harness_changed(self):
        before, after = run.plan(), fenced.plan()
        self.assertEqual({name for name, value in before.items() if after[name] != value}, {'compiled', 'binary'})
        self.assertEqual(set(before), set(after))
        original, amended = run.projection(before), fenced.projection()
        self.assertEqual(original | {'evidence': amended['evidence']}, amended)

    def test_integration(self):
        source = fence.source()
        original = build.source((ROOT / build.KERNEL).read_bytes())
        self.assertEqual(source.split(b'extern "C" __global__')[1].split(b'struct Operands')[0],
                         original.split(b'extern "C" __global__')[1].split(b'struct Operands')[0])
        ordered = (b'fence.claim(', b'"DISPATCH %lu', b'"record flush"', b'++captured;', b'fence.arm(',
                   b'rocprofiler_start_context(', b'hipDeviceSynchronize()', b'fence.wait(',
                   b'rocprofiler_stop_context(', b'captured == ordinal', b'"CHECK %c')
        positions = [source.index(token) for token in ordered]
        self.assertEqual(positions, sorted(positions))

    def test_deferred_completion(self):
        @lru_cache(maxsize=128)
        def histogram(domain, label):
            return ' '.join(f'{index}:{domain}:{20000 if index == label else 0}' for index in range(16))

        with TemporaryDirectory() as directory:
            executable = Path(directory) / 'test_fence'
            subprocess.run(['g++', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror', '-pthread',
                            ROOT / 'tools/chanphase/test_fence.cpp', '-o', executable], check=True)
            trace = subprocess.check_output([executable], timeout=10).splitlines()
            self.assertEqual(list(map(int, trace)), [3 * index + 1 for index in range(len(phase.sites()))])
            path = Path(directory) / 'synthetic'
            with path.open('x', encoding='ascii') as stream:
                for name in phase.METRICS:
                    print('METRIC', name, 'DIMENSION_INSTANCE:16 DIMENSION_XCC:8', file=stream)
                for dispatch, (_, matrices) in zip(trace, fixture(), strict=True):
                    print('DISPATCH', int(dispatch), 11, 1, 57953, file=stream)
                    for name, matrix in zip(phase.METRICS, matrices, strict=True):
                        print(name, *(histogram(domain, row.index(20000)) for domain, row in enumerate(matrix)),
                              file=stream)
            for actual, expected in zip(phase.decode(pack(path)), fixture(), strict=True):
                self.assertEqual(actual[0], expected[0])
                self.assertEqual(list(actual[1]), expected[1])
            prefix = path.read_bytes().splitlines(keepends=True)[:2 + 420 * 3]
            path.write_bytes(b''.join(prefix))
            subset = diagnostic.restricted(pack(path))['totals']
            self.assertEqual(subset['challenge'] + subset['anchor_recheck'], 1312)
            self.assertEqual(subset['challenge_wrong'] + subset['anchor_recheck_wrong'], 0)
            with self.assertRaises(ValueError):
                phase.score(phase.decode(pack(path)))
            path.write_bytes(b''.join(prefix[:-1]))
            with self.assertRaises(ValueError):
                diagnostic.restricted(pack(path))
            self.assertEqual(len(phase.sites()), 5824)
