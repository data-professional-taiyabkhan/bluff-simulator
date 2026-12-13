"""Run all experiments and save results to results/*.csv."""
import csv
import os
import time

from bluff import RandomBot, HonestBot, CounterBot, MemoryBot, TricksterBot
from bluff.experiments import run

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results')
os.makedirs(OUT, exist_ok=True)
N = int(os.environ.get('GAMES', 20000))


def save(name, rows, extra=None):
    with open(os.path.join(OUT, name), 'w', newline='') as f:
        keys = list(rows[0].keys()) + (list(extra[0].keys()) if extra else [])
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for i, r in enumerate(rows):
            w.writerow({**r, **(extra[i] if extra else {})})


def variant(**flags):
    cls = type('MemoryVariant', (MemoryBot,), flags)
    return cls


t0 = time.time()

# 1. One player of each kind vs three coin-flippers (the original game's logic)
exp1 = []
for cls in (RandomBot, HonestBot, CounterBot, MemoryBot, TricksterBot):
    rows, steps = run([(cls().name, cls)] + [(f'Random{i}', RandomBot) for i in range(3)], games=N, seed=1)
    r = rows[0]
    r['avg_turns'] = steps
    exp1.append(r)
    print(f"[1] {cls().name:9s} vs 3 Random: win {r['win_rate']:.1%} ± {r['ci95']:.1%}")
save('exp1_one_vs_three_random.csv', exp1)

# 2. All five kinds at one 5-player table (fair share 20%)
rows, steps = run([(c().name, c) for c in (RandomBot, HonestBot, CounterBot, MemoryBot, TricksterBot)], games=2 * N, seed=2)
for r in rows:
    print(f"[2] {r['player']:8s} win {r['win_rate']:.1%} ± {r['ci95']:.1%}  check acc {r['check_accuracy']:.0%}  "
          f"bluff {r['bluff_rate']:.0%}  caught {r['caught_rate']:.0%}  checks/game {r['checks_per_game']:.2f}")
save('exp2_mixed_table.csv', rows)

# 3. What is each kind of memory worth? One player vs three Counters (who already count their own hand)
exp3 = []
variants = [
    ('Counter (no memory)', CounterBot),
    ('+ skip memory only', variant(use_skips=True, use_reveals=False, use_record=False)),
    ('+ revealed cards only', variant(use_skips=False, use_reveals=True, use_record=False)),
    ('+ lie track record only', variant(use_skips=False, use_reveals=False, use_record=True)),
    ('Full memory', MemoryBot),
]
for label, cls in variants:
    rows, steps = run([(label, cls)] + [(f'Counter{i}', CounterBot) for i in range(3)], games=N, seed=3)
    exp3.append(rows[0])
    print(f"[3] {label:26s} vs 3 Counter: win {rows[0]['win_rate']:.1%} ± {rows[0]['ci95']:.1%}")
save('exp3_memory_ablation.csv', exp3)

# 4. Table size: one Memory player vs (n-1) Random
exp4 = []
for n in range(3, 9):
    rows, steps = run([('Memory', MemoryBot)] + [(f'Random{i}', RandomBot) for i in range(n - 1)], games=N, seed=4)
    r = rows[0]
    exp4.append({'players': n, 'win_rate': r['win_rate'], 'ci95': r['ci95'], 'fair_share': 1 / n,
                 'lift': r['win_rate'] * n})
    print(f"[4] {n} players: Memory win {r['win_rate']:.1%} vs fair {1/n:.1%}  ({r['win_rate']*n:.1f}x)")
save('exp4_table_size.csv', exp4)

# 5. Does the trick pay? Trickster = Counter + the fake-four trick. Same opponents, with and without the trick.
exp5 = []
for opp in (RandomBot, CounterBot, MemoryBot):
    for me in (CounterBot, TricksterBot):
        rows, steps = run([(me().name, me)] + [(f'{opp().name}{i}', opp) for i in range(3)], games=N, seed=5)
        exp5.append({'player': me().name, 'opponents': opp().name, 'win_rate': rows[0]['win_rate'], 'ci95': rows[0]['ci95']})
        print(f"[5] {me().name:9s} vs 3 {opp().name:7s}: win {rows[0]['win_rate']:.1%} ± {rows[0]['ci95']:.1%}")
save('exp5_trick.csv', exp5)

print(f"done in {time.time()-t0:.0f}s")
