"""Tiny OpenRouter client (standard library only).

The API key is read from the environment or from the project's .env file, never printed.
Any variable whose name looks like OPENROUTER_API_KEY / Open_Router works.
"""
import json
import os
import time
import urllib.error
import urllib.request

BASE = 'https://openrouter.ai/api/v1'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_key():
    for name in ('OPENROUTER_API_KEY', 'OPEN_ROUTER', 'Open_Router', 'OPENROUTER_KEY'):
        if os.environ.get(name):
            return os.environ[name].strip()
    path = os.path.join(ROOT, '.env')
    if os.path.exists(path):
        for line in open(path, encoding='utf-8-sig'):
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            name, value = line.split('=', 1)
            name = name.strip().lower().replace('export ', '')
            value = value.strip().strip('"').strip("'")
            if ('open' in name and 'router' in name) or value.startswith('sk-or-'):
                return value
    raise RuntimeError('No OpenRouter key found. Put OPENROUTER_API_KEY=... in .env')


def _request(method, path, key=None, body=None, timeout=120):
    headers = {'Content-Type': 'application/json',
               'HTTP-Referer': 'https://github.com/data-professional-taiyabkhan/bluff-simulator',
               'X-Title': 'Bluff Simulator'}
    if key:
        headers['Authorization'] = f'Bearer {key}'
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


class OpenRouter:
    def __init__(self, model, key=None, temperature=0.3, max_tokens=3000, retries=4):
        self.model = model
        self.key = key or load_key()
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.retries = retries
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.cost = 0.0
        self.calls = 0

    def chat(self, prompt, system=None):
        messages = ([{'role': 'system', 'content': system}] if system else []) + [{'role': 'user', 'content': prompt}]
        body = {'model': self.model, 'messages': messages, 'temperature': self.temperature,
                'max_tokens': self.max_tokens, 'usage': {'include': True},
                'reasoning': {'effort': 'low', 'exclude': True}}
        delay = 2.0
        for attempt in range(self.retries + 1):
            try:
                out = _request('POST', '/chat/completions', self.key, body)
                self.calls += 1
                usage = out.get('usage') or {}
                self.prompt_tokens += usage.get('prompt_tokens', 0) or 0
                self.completion_tokens += usage.get('completion_tokens', 0) or 0
                self.cost += float(usage.get('cost', 0) or 0)
                choice = out['choices'][0]
                content = choice['message'].get('content') or ''
                if not content.strip():
                    raise ValueError(f"empty answer (finish_reason={choice.get('finish_reason')})")
                return content
            except urllib.error.HTTPError as e:
                if e.code in (400, 401, 402, 403) or attempt == self.retries:
                    raise RuntimeError(f'OpenRouter HTTP {e.code}: {e.read().decode()[:300]}') from None
            except (urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError):
                if attempt == self.retries:
                    raise
            time.sleep(delay)
            delay *= 2


def key_info(key=None):
    return _request('GET', '/key', key or load_key())


def credits(key=None):
    return _request('GET', '/credits', key or load_key())


def models():
    return _request('GET', '/models')['data']
