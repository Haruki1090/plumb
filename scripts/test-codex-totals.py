#!/usr/bin/env python3
"""Regression tests for Codex no-op cumulative snapshots and their adjacent usage records."""

import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('codex_audit', ROOT / 'scripts/codex_audit.py')
CODEX_AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CODEX_AUDIT)


def usage(input_tokens=100, cached=60, write=10, output=20, reasoning=0):
    return {
        'input_tokens': input_tokens,
        'cached_input_tokens': cached,
        'cache_write_input_tokens': write,
        'output_tokens': output,
        'reasoning_output_tokens': reasoning,
        'total_tokens': input_tokens + output,
    }


def event(total, last):
    return {'type': 'event_msg', 'payload': {'type': 'token_count', 'info': {
        'total_token_usage': total, 'last_token_usage': last,
    }}}


def token_record(single, thread, thread_id=None):
    payload = {
        'model': 'gpt-test', 'usage': single, 'thread_token_usage': thread,
    }
    if thread_id is not None:
        payload['thread_id'] = thread_id
    return {'type': 'token_usage_record', 'timestamp': '2026-12-15T00:00:01Z', 'payload': payload}


class CodexTotalTests(unittest.TestCase):
    def test_state_from_older_version_needs_no_new_fields(self):
        normalizer = CODEX_AUDIT.CodexNormalizer()
        normalizer.previous = usage()
        normalizer.sequence = 1
        normalizer.restore_state()
        result = normalizer.accept(event(usage(150, 70, 10, 25), usage(50, 10, 0, 5)))
        self.assertEqual(result['requestId'], 'codex-2')

    def test_noop_snapshot_recovers_adjacent_usage_once(self):
        normalizer = CODEX_AUDIT.CodexNormalizer()
        first = usage()
        self.assertEqual(normalizer.accept(event(first, first))['requestId'], 'codex-1')

        omitted = usage(30, 20, 0, 5)
        thread = usage(130, 80, 10, 25)
        self.assertIsNone(normalizer.accept(token_record(omitted, thread)))
        marker = dict(usage(0, 0, 0, 0), total_tokens=31_981)
        recovered = normalizer.accept(event(first, marker))
        self.assertEqual(recovered['requestId'], 'codex-2')
        self.assertEqual(recovered['timestamp'], '2026-12-15T00:00:01Z')
        self.assertEqual(recovered['message']['usage'], {
            'input_tokens': 10,
            'cache_read_input_tokens': 20,
            'cache_creation_input_tokens': 0,
            'output_tokens': 5,
            'output_tokens_details': {'thinking_tokens': 0},
        })

        total = usage(250, 160, 20, 50)
        last = usage(150, 100, 10, 30)
        result = normalizer.accept(event(total, last))
        self.assertEqual(result['requestId'], 'codex-3')
        self.assertEqual(result['message']['usage']['input_tokens'], 40)

    def test_second_noop_reconciles_prior_recovery_offset(self):
        normalizer = CODEX_AUDIT.CodexNormalizer()
        first = usage()
        normalizer.accept(event(first, first))
        marker = dict(usage(0, 0, 0, 0), total_tokens=30_045)

        omitted = usage(30, 20, 0, 5)
        normalizer.accept(token_record(omitted, usage(130, 80, 10, 25)))
        normalizer.accept(event(first, marker))

        second = usage(40, 30, 0, 6)
        # token_count remains behind by the first omitted request, while thread usage includes both.
        thread = usage(170, 110, 10, 31)
        normalizer.accept(token_record(second, thread))
        self.assertEqual(normalizer.accept(event(first, marker))['requestId'], 'codex-3')

    def test_later_cumulative_catchup_is_not_counted_twice(self):
        normalizer = CODEX_AUDIT.CodexNormalizer()
        first = usage()
        normalizer.accept(event(first, first))
        omitted = usage(30, 20, 0, 5)
        normalizer.accept(token_record(omitted, usage(130, 80, 10, 25)))
        marker = dict(usage(0, 0, 0, 0), total_tokens=31_981)
        normalizer.accept(event(first, marker))

        last = usage(40, 30, 0, 6)
        # This cumulative total now includes both the recovered request and the new last request.
        result = normalizer.accept(event(usage(170, 110, 10, 31), last))
        self.assertEqual(result['requestId'], 'codex-3')
        self.assertEqual(result['message']['usage']['output_tokens'], 6)
        self.assertTrue(all(value == 0 for value in normalizer.recovered.values()))

    def test_recovery_record_must_belong_to_the_rollout_thread(self):
        normalizer = CODEX_AUDIT.CodexNormalizer()
        normalizer.accept({'type': 'session_meta', 'payload': {'id': 'thread-a'}})
        first = usage()
        normalizer.accept(event(first, first))
        normalizer.accept(token_record(usage(30, 20, 0, 5), usage(130, 80, 10, 25), 'thread-b'))
        marker = dict(usage(0, 0, 0, 0), total_tokens=31_981)
        with self.assertRaisesRegex(ValueError, 'another thread'):
            normalizer.accept(event(first, marker))

    def test_only_exact_corroborated_noop_is_accepted(self):
        first = usage()
        marker = dict(usage(0, 0, 0, 0), total_tokens=31_981)
        valid_record = token_record(usage(30, 20, 0, 5), usage(130, 80, 10, 25))
        cases = (
            ('initial', [event(first, marker)]),
            ('advancing', [event(first, first), valid_record,
                           event(usage(250, 160, 20, 50), marker)]),
            ('missing record', [event(first, first), event(first, marker)]),
            ('wrong thread total', [event(first, first),
                                    token_record(usage(30, 20, 0, 5), usage(129, 80, 10, 25)),
                                    event(first, marker)]),
            ('nonzero classified marker', [event(first, first), valid_record,
                                           event(first, dict(marker, output_tokens=1))]),
            ('malformed marker', [event(first, first), valid_record,
                                  event(first, dict(marker, input_tokens=-1))]),
        )
        for name, records in cases:
            with self.subTest(name=name):
                normalizer = CODEX_AUDIT.CodexNormalizer()
                with self.assertRaises(ValueError):
                    for record in records:
                        normalizer.accept(record)

    def test_invalid_cumulative_total_still_fails_before_recovery(self):
        normalizer = CODEX_AUDIT.CodexNormalizer()
        first = usage()
        normalizer.accept(event(first, first))
        normalizer.accept(token_record(usage(30, 20, 0, 5), usage(130, 80, 10, 25)))
        marker = dict(usage(0, 0, 0, 0), total_tokens=31_981)
        with self.assertRaisesRegex(ValueError, 'total tokens disagree'):
            normalizer.accept(event(dict(first, total_tokens=121), marker))


if __name__ == '__main__':
    unittest.main()
