"""Normalize scoped Codex cumulative usage snapshots without reading message text into reports."""


class CodexNormalizer:
    fields = ('input_tokens', 'cached_input_tokens', 'output_tokens',
              'cache_write_input_tokens', 'reasoning_output_tokens')

    def __init__(self):
        self.previous = None
        self.recovered = {name: 0 for name in self.fields}
        self.pending_token_usage = None
        self.sequence = 0
        self.model = None
        self.session_id = None
        # A subagent's rollout opens with its own session_meta and then repeats its parent's: the
        # ids the first one names as its origin, and what the first one says the thread is.
        self.parents = []
        self.thread_source = None
        self.agent_role = None

    def counters(self, raw, allow_noop_total=False):
        if not isinstance(raw, dict):
            raise ValueError('missing native token usage object')
        result = {}
        for index, name in enumerate(self.fields):
            value = raw.get(name)
            if value is None and index >= 3:
                result[name] = None
                continue
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f'invalid native usage counter: {name}')
            result[name] = value
        if result['cached_input_tokens'] + (result['cache_write_input_tokens'] or 0) > result['input_tokens']:
            raise ValueError('native cache subsets exceed total input')
        if result['reasoning_output_tokens'] is not None and result['reasoning_output_tokens'] > result['output_tokens']:
            raise ValueError('native reasoning subset exceeds total output')
        if 'total_tokens' in raw:
            reported = raw['total_tokens']
            if isinstance(reported, bool) or not isinstance(reported, int) or reported < 0:
                raise ValueError('invalid native usage counter: total_tokens')
            if reported != result['input_tokens'] + result['output_tokens']:
                # After compaction Codex can repeat the cumulative snapshot with every classified
                # last counter zero while total_tokens describes context, not new usage. Only that
                # exact no-op shape may be reconciled from the adjacent token_usage_record.
                if not allow_noop_total or any(value != 0 for value in result.values()):
                    raise ValueError('native total tokens disagree with input plus output')
        return result

    def saved_counters(self, raw):
        """Keep only counter fields that a later no-op reconciliation can use."""
        if not isinstance(raw, dict):
            return None
        saved = {}
        for name in self.fields:
            value = raw.get(name)
            # Preserve numeric invalidity for the later fail-closed check, but never retain an
            # arbitrary object or string from a record that may sit pending across captures.
            saved[name] = value if value is None or isinstance(value, int) else False
        if 'total_tokens' in raw:
            value = raw['total_tokens']
            saved['total_tokens'] = value if isinstance(value, int) else False
        return saved

    def restore_state(self, recovered=None, pending=None):
        """Restore additions to the saved normalizer state; older state has neither."""
        if recovered is not None:
            if not isinstance(recovered, dict):
                raise ValueError('invalid saved native recovered counters')
            restored = {}
            for name in self.fields:
                value = recovered.get(name)
                if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                    raise ValueError(f'invalid saved native recovered counter: {name}')
                restored[name] = value
            self.recovered = restored
        if pending is not None:
            allowed = {'usage', 'thread_token_usage', 'timestamp', 'model',
                       'thread_id', 'thread_id_present'}
            if not isinstance(pending, dict) or set(pending) - allowed:
                raise ValueError('invalid saved native pending token usage')
            if not isinstance(pending.get('thread_id_present'), bool):
                raise ValueError('invalid saved native pending token usage')
            for name in ('timestamp', 'model', 'thread_id'):
                if pending.get(name) is not None and not isinstance(pending[name], str):
                    raise ValueError('invalid saved native pending token usage')
            for name in ('usage', 'thread_token_usage'):
                if pending.get(name) is not None and not isinstance(pending[name], dict):
                    raise ValueError('invalid saved native pending token usage')
                counters = pending.get(name)
                if counters is not None:
                    allowed_counters = set(self.fields) | {'total_tokens'}
                    if set(counters) - allowed_counters or any(
                            isinstance(value, bool) or value is not None and not isinstance(value, int)
                            for value in counters.values()):
                        raise ValueError('invalid saved native pending token usage')
            self.pending_token_usage = pending

    def response(self, usage, timestamp, model=None):
        self.sequence += 1
        cache_write = usage['cache_write_input_tokens']
        uncached = (usage['input_tokens'] - usage['cached_input_tokens'] - cache_write
                    if cache_write is not None else None)
        return {
            'type': 'assistant', 'requestId': f'codex-{self.sequence}',
            'timestamp': timestamp, '_native_context': usage['input_tokens'],
            'message': {'model': model or self.model, 'usage': {
                'input_tokens': uncached, 'cache_read_input_tokens': usage['cached_input_tokens'],
                'cache_creation_input_tokens': cache_write, 'output_tokens': usage['output_tokens'],
                'output_tokens_details': {'thinking_tokens': usage['reasoning_output_tokens']},
            }},
        }

    def recover_noop(self, total):
        record = self.pending_token_usage
        if record is None:
            raise ValueError('native no-op snapshot has no adjacent token usage record')
        if record['thread_id_present']:
            thread_id = record.get('thread_id')
            if not thread_id:
                raise ValueError('invalid native token usage record thread identity')
            if self.session_id is not None and thread_id != self.session_id:
                raise ValueError('native token usage record belongs to another thread')
        usage = self.counters(record.get('usage'))
        thread = self.counters(record.get('thread_token_usage'))
        for name in self.fields:
            if ((total[name] is None) != (usage[name] is None) or
                    (total[name] is None) != (thread[name] is None)):
                raise ValueError(f'native token usage record coverage disagrees: {name}')
            if total[name] is not None:
                expected = total[name] + self.recovered[name] + usage[name]
                if thread[name] != expected:
                    raise ValueError(f'native token usage record disagrees with cumulative usage: {name}')
        for name in self.fields:
            if usage[name] is not None:
                self.recovered[name] += usage[name]
        self.pending_token_usage = None
        model = record.get('model')
        return self.response(usage, record.get('timestamp'), model)

    def accept(self, record):
        kind = record.get('type')
        payload = record.get('payload')
        if not isinstance(payload, dict):
            return None
        if kind == 'session_meta':
            session_id = payload.get('id')
            if not isinstance(session_id, str) or not session_id:
                raise ValueError('missing native session identity')
            if self.session_id is None:
                self.session_id = session_id
                self.parents = sorted({value for value in (payload.get('forked_from_id'), payload.get('parent_thread_id'))
                                       if isinstance(value, str) and value and value != session_id})
                self.thread_source = payload.get('thread_source')
                self.agent_role = payload.get('agent_role')
            elif session_id != self.session_id and session_id not in self.parents:
                # The header of the thread this one was forked from is expected; any other identity
                # means two sessions share the file, and their totals cannot be told apart.
                raise ValueError('multiple native sessions in one transcript')
            return None
        if kind == 'turn_context':
            self.model = payload.get('model')
            return None
        if kind == 'token_usage_record':
            # Normally this is a duplicate of the cumulative event stream. Keep only the adjacent
            # record so a later exact no-op snapshot can prove and recover the omitted request.
            thread_id = payload.get('thread_id')
            self.pending_token_usage = {
                'usage': self.saved_counters(payload.get('usage')),
                'thread_token_usage': self.saved_counters(payload.get('thread_token_usage')),
                'timestamp': record.get('timestamp') if isinstance(record.get('timestamp'), str) else None,
                'model': payload.get('model') if isinstance(payload.get('model'), str) else None,
                'thread_id': thread_id if isinstance(thread_id, str) else None,
                'thread_id_present': 'thread_id' in payload,
            }
            return None
        if kind == 'response_item' and payload.get('type') in ('function_call_output', 'custom_tool_call_output'):
            return {'type': 'user', 'message': {'content': [
                {'type': 'tool_result', 'content': payload.get('output')}]}}
        if kind != 'event_msg':
            # Per-response token_usage_record duplicates the cumulative event stream.
            return None
        if payload.get('type') == 'task_started':
            return {'type': 'user', 'message': {'content': ''}}
        if payload.get('type') != 'token_count' or payload.get('info') is None:
            return None
        info = payload['info']
        if not isinstance(info, dict):
            raise ValueError('invalid native token_count info')
        total = self.counters(info.get('total_token_usage'))
        duplicate = total == self.previous
        last_raw = info.get('last_token_usage')
        last = self.counters(last_raw, allow_noop_total=duplicate)
        for name in self.fields:
            if (total[name] is None) != (last[name] is None):
                raise ValueError(f'native total/last counter coverage disagrees: {name}')
        noop = (duplicate and last_raw.get('total_tokens', 0) != 0 and
                all(value == 0 for value in last.values()))
        if noop:
            return self.recover_noop(total)
        if duplicate:
            self.pending_token_usage = None
            return None
        if self.previous is None:
            if total != last:
                raise ValueError('native transcript starts with an unobserved usage prefix')
        else:
            caught_up = {}
            for name in self.fields:
                old, new = self.previous[name], total[name]
                if (old is None) != (new is None):
                    raise ValueError(f'native counter coverage changed: {name}')
                if new is not None:
                    delta = new - old
                    recovered = delta - last[name]
                    if new < old or recovered < 0 or recovered > self.recovered[name]:
                        raise ValueError(f'native counter reset or missing snapshot: {name}')
                    caught_up[name] = recovered
            for name, value in caught_up.items():
                self.recovered[name] -= value
        self.previous = total
        self.pending_token_usage = None
        return self.response(last, record.get('timestamp'))
