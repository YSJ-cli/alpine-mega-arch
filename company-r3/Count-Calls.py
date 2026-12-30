"""Estimate unique calls in the current production session without displaying identifiers."""
import json
import os
from pathlib import Path
from uuid import UUID

TARGET = 'pirten/gpt-6.3-astra'
UNKNOWN = '模型待核实，调用次数未知'


def estimate(path, thread):
    identifiers = set()
    models = set()
    owner = current = None
    with path.open('rb') as source:
        for line in source:
            if not line.endswith(b'\n'):
                continue
            if not any(tag in line[:240] for tag in (b'"session_meta"', b'"turn_context"', b'"token_usage_record"')):
                continue
            event = json.loads(line)
            data = event['payload']
            if event['type'] == 'session_meta':
                owner = data.get('id')
            elif event['type'] == 'turn_context' and data.get('model'):
                current = data['model']
            elif event['type'] == 'token_usage_record' and data.get('thread_id') == thread:
                models.add(data.get('model'))
                key = data.get('response_id')
                if not isinstance(key, str) or not key.strip():
                    return UNKNOWN
                identifiers.add(key)
    if owner != thread or not current:
        return UNKNOWN
    if current != TARGET:
        return '模型未匹配，调用次数未知'
    if models != {TARGET} or not identifiers:
        return UNKNOWN
    return f'模型已匹配，估算调用 {len(identifiers)} 次'


def summary():
    try:
        thread = str(UUID(os.environ.get('CODEX_THREAD_ID', '')))
        home = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex')
        matches = list((home / 'sessions').glob(f'????/??/??/rollout-*-{thread}.jsonl'))
        return estimate(matches[0], thread) if len(matches) == 1 else UNKNOWN
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        return UNKNOWN


if __name__ == '__main__':
    print(summary())
