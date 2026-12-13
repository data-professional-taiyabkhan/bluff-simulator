"""Summarise the LLM runs in results/llm_runs/*.jsonl into results/exp7_llm.csv."""
import csv
import glob
import json
import math
import os

ROOT = os.path.dirname(os.path.abspath(__file__))


def wilson(k, n, z=1.96):
    if n == 0:
        return 0, 0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


rows = []
for path in sorted(glob.glob(os.path.join(ROOT, 'results', 'llm_runs', '*.jsonl'))):
    recs = [json.loads(l) for l in open(path, encoding='utf-8') if l.strip()]
    if not recs:
        continue
    label = next(n for n in recs[0]['seats'] if n not in ('Shark', 'Counter', 'Random'))
    n = len(recs)
    wins = {}
    for r in recs:
        wins[r['winner']] = wins.get(r['winner'], 0) + 1
    k = wins.get(label, 0)
    lo, hi = wilson(k, n)
    st = {}
    for r in recs:
        for key, v in r['stats'].get(label, {}).items():
            st[key] = st.get(key, 0) + v
    decisions = sum(len(r['decisions']) for r in recs)
    fallbacks = sum(sum(r['fallbacks'].values()) for r in recs)
    rows.append({
        'model': recs[0]['model'], 'player': label, 'games': n, 'wins': k, 'win_rate': round(k / n, 4),
        'ci_low': round(lo, 4), 'ci_high': round(hi, 4),
        'shark_win_rate': round(wins.get('Shark', 0) / n, 4), 'counter_win_rate': round(wins.get('Counter', 0) / n, 4),
        'random_win_rate': round(wins.get('Random', 0) / n, 4),
        'checks_per_game': round(st.get('checks', 0) / n, 2),
        'check_accuracy': round(st['checks_right'] / st['checks'], 3) if st.get('checks') else '',
        'bluff_rate': round(st['bluffs'] / st['plays'], 3) if st.get('plays') else '',
        'caught_rate': round(st['caught'] / st['bluffs'], 3) if st.get('bluffs') else '',
        'decisions': decisions, 'fallbacks': fallbacks,
        'cost_usd': round(sum(r['cost'] for r in recs), 4),
        'avg_seconds_per_game': round(sum(r['seconds'] for r in recs) / n, 1),
    })

out = os.path.join(ROOT, 'results', 'exp7_llm.csv')
if rows:
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
for r in rows:
    print(f"{r['player']:22s} {r['wins']:3d}/{r['games']} wins = {r['win_rate']:.0%} "
          f"(95% CI {r['ci_low']:.0%}-{r['ci_high']:.0%}) | Shark {r['shark_win_rate']:.0%} | "
          f"checks/game {r['checks_per_game']} acc {r['check_accuracy']} | bluff {r['bluff_rate']} caught {r['caught_rate']} | "
          f"{r['fallbacks']}/{r['decisions']} fallbacks | ${r['cost_usd']}")
print('total cost $', round(sum(r['cost_usd'] for r in rows), 3))
