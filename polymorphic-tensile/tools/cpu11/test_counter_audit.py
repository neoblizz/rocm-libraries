"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_counter_audit. Synthetic W2 refusal checks."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import counter_audit, exposure, resolution, supply, wire
from graph_origami.evidence import encode, parse, sha


class CounterAuditTest(unittest.TestCase):
    def test_job_digest_is_raw_jsonl_not_the_normalized_pair(self):
        lines = [b'{"tag":"w-cache", "kind":"counter-start"}\n', b'{"tag":"w-cache", "kind":"counter-exit"}\n']
        digest = {counter_audit.LEDGER: sha(b''.join(lines))}
        job = dict(job='job', start='then', end='later', cards={})
        proof = dict(job, tag='w-cache', hashes=digest)
        binding = dict(devices={'0': {}})
        with patch.object(exposure, 'job', return_value=10), patch.object(exposure, 'ledger', return_value=job), \
                patch.object(supply, 'blob', return_value=b'{"tag":"other"}\n'.join(lines)):
            args = 'pin', proof, {}, binding, wire.COUNTERS, 0
            self.assertEqual(counter_audit.ledger(*args), (job, 10))
            digest[counter_audit.LEDGER] = sha(encode(list(map(parse, lines))))
            with self.assertRaisesRegex(ValueError, 'ledger'):
                counter_audit.ledger(*args)

    def test_silence_requires_all_dispatches_and_no_score(self):
        raw = b''.join(b'{"counters": {"event": 0}, "ordinal": %d}\n' % ordinal for ordinal in range(1, 761))
        keys = [phase + '/' + key for phase in wire.COUNTERS for key in resolution.IDS]
        coverage = {key: dict(dispatches=760, nonzero={'event': 0}, sha256=sha(raw)) for key in keys}
        audit = dict(admitted=False, coverage=coverage, failures=[key + ': silent event' for key in keys])
        self.assertEqual(counter_audit.silent(audit, ['event']), sha(raw))
        for change in [dict(sha256=sha(raw[:-1])), dict(dispatches=759), dict(nonzero={'event': 1})]:
            changed = deepcopy(audit)
            changed['coverage'][keys[-1]].update(change)
            with self.assertRaisesRegex(ValueError, 'silent streams'):
                counter_audit.silent(changed, ['event'])
        for change in [dict(score={}), dict(admitted=True), dict(failures=[]), dict(coverage={})]:
            with self.assertRaises(ValueError):
                counter_audit.silent(dict(audit, **change), ['event'])

    def test_remaining_keeps_the_original_binding_and_cannot_retry_cache(self):
        names = ['cache', 'ea', 'sq', 'size']
        plan = dict(kind='counter', binding='B8', groups={name: [name] for name in names},
                    commands={'w-' + name: ['run', name] for name in names}, worker_sha256='before')
        after = counter_audit.remaining(plan, 'after')
        self.assertEqual(after['binding'], plan['binding'])
        self.assertEqual(after['commands'], {'w-' + name: ['run', name] for name in names[1:]})
        self.assertEqual(after['groups'], {name: [name] for name in names[1:]})
        self.assertIn('cache', plan['groups'])
        with self.assertRaisesRegex(ValueError, 'counter set'):
            counter_audit.remaining(after, 'other')
