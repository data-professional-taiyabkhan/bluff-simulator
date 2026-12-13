"""Check the OpenRouter key and list candidate models with prices. Never prints the key."""
import json
import os

from bluff import openrouter as orc

key = orc.load_key()
print('key found:', 'yes', '| looks like an OpenRouter key:', key.startswith('sk-or-'), '| length:', len(key))
try:
    info = orc.key_info(key).get('data', {})
    print('key usage so far ($):', info.get('usage'), '| limit ($):', info.get('limit'),
          '| limit remaining ($):', info.get('limit_remaining'), '| free tier:', info.get('is_free_tier'))
except Exception as e:
    print('key info failed:', str(e)[:200])
try:
    c = orc.credits(key).get('data', {})
    print('credits bought ($):', c.get('total_credits'), '| used ($):', c.get('total_usage'))
except Exception as e:
    print('credits lookup failed:', str(e)[:200])

ms = orc.models()
keep = []
for m in ms:
    p = m.get('pricing', {})
    try:
        pin, pout = float(p.get('prompt', 0)) * 1e6, float(p.get('completion', 0)) * 1e6
    except ValueError:
        continue
    keep.append({'id': m['id'], 'in_per_M': round(pin, 3), 'out_per_M': round(pout, 3),
                 'context': m.get('context_length'), 'created': m.get('created'),
                 'params': ','.join(m.get('supported_parameters', [])[:30])})
os.makedirs(os.path.join(orc.ROOT, 'results', 'llm_runs'), exist_ok=True)
path = os.path.join(orc.ROOT, 'results', 'llm_runs', 'openrouter_models.json')
json.dump(keep, open(path, 'w'), indent=0)
print('models listed:', len(keep), '->', path)
fams = ('anthropic/', 'openai/', 'google/', 'deepseek/', 'x-ai/', 'meta-llama/', 'qwen/', 'mistralai/', 'moonshotai/')
recent = sorted([k for k in keep if k['id'].startswith(fams) and k['in_per_M'] > 0],
                key=lambda k: -(k['created'] or 0))[:45]
for k in recent:
    print(f"{k['id']:55s} in ${k['in_per_M']:<7} out ${k['out_per_M']:<7} ctx {k['context']}")

# one tiny live call to prove the key works end to end
cli = orc.OpenRouter(os.environ.get('PROBE_MODEL', 'openai/gpt-4o-mini'), key=key, max_tokens=20)
try:
    print('test call:', cli.chat('Reply with the single word: ready').strip()[:40], '| cost $', round(cli.cost, 6))
except Exception as e:
    print('test call failed:', str(e)[:300])
