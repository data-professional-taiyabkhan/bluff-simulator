"""Send one real game prompt to each model and show exactly what comes back (never prints the key)."""
import json
import os
import sys
import time

from bluff import Game, RandomBot, CounterBot, ToolkitBot
from bluff.llm_bot import LLMBot, RULES, SYSTEM
from bluff import openrouter as orc

models = sys.argv[1:] or ['anthropic/claude-haiku-5.5', 'openai/gpt-6-luna', 'deepseek/deepseek-v4.1-flash',
                          'google/gemini-3.5-flash-lite']


class Capture:
    """Stands in for the client: grabs the first turn prompt the LLM player builds."""
    def __init__(self):
        self.prompt = None
        self.cost = 0

    def chat(self, prompt, system=None):
        if self.prompt is None and 'It is your turn' in prompt:
            self.prompt = prompt
        raise RuntimeError('capture only')


cap = Capture()
llm = LLMBot(cap)
bots = [CounterBot(), llm, RandomBot(), ToolkitBot(count=True, memory=True, trick=True, name='Shark')]
g = Game(bots, seed=3, record=True)
llm.game = g
g.play()
prompt = cap.prompt
print('prompt length (chars):', len(prompt))
key = orc.load_key()
for m in models:
    for variant in ('reasoning low+exclude',):
        body = {'model': m, 'messages': [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': prompt}],
                'temperature': 0.3, 'max_tokens': int(os.environ.get('MAXTOK', 300)), 'usage': {'include': True}}
        if variant.startswith('reasoning'):
            body['reasoning'] = {'effort': 'low', 'exclude': True}
        try:
            t0 = time.time()
            out = orc._request('POST', '/chat/completions', key, body)
            dt = time.time() - t0
            ch = out['choices'][0]
            msg = ch.get('message', {})
            u = out.get('usage', {})
            print(f"\n== {m} [{variant}] finish={ch.get('finish_reason')} | tokens in {u.get('prompt_tokens')} "
                  f"out {u.get('completion_tokens')} reasoning {((u.get('completion_tokens_details') or {}).get('reasoning_tokens'))} "
                  f"cost {u.get('cost')} | {dt:.1f}s")
            print('content:', repr((msg.get('content') or '')[:300]))
            if msg.get('reasoning'):
                print('reasoning field (first 120 chars):', repr(str(msg.get('reasoning'))[:120]))
        except Exception as e:
            print(f'\n== {m} [{variant}] ERROR', str(e)[:300])
