"""Which skills win at Bluff? One player gets any combination of four tools
(honesty, counting, memory, trick) and plays against three opponents of one kind.
Seats are shuffled every game. Results go to results/exp6_toolkit.csv and exp6_effects.csv."""
import csv
import itertools
import os
import random
import time
import zlib
from multiprocessing import Pool

from bluff import Game, RandomBot, CounterBot, MemoryBot, ToolkitBot

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results')
N = int(os.environ.get('GAMES', 15000))
FIELDS = {'casual': RandomBot, 'typical': CounterBot, 'sharp': MemoryBot}
FIELD_LABEL = {'casual': '3 coin-flippers', 'typical': '3 players who count their own cards',
               'sharp': '3 players who count and remember'}


def play_block(args):
    honest, count, memory, trick, field, seed, games = args
    rng = random.Random(seed)
    wins = 0
    for _ in range(games):
        me = ToolkitBot(honest, count, memory, trick)
        bots = [me] + [FIELDS[field]() for _ in range(3)]
        rng.shuffle(bots)
        result = Game(bots, seed=rng.random()).play()
        if result['winner'] is not None and bots[result['winner']] is me:
            wins += 1
    return wins


if __name__ == '__main__':
    t0 = time.time()
    combos = list(itertools.product([False, True], repeat=4))
    jobs, keys = [], []
    blocks = 6
    for field in FIELDS:
        for c in combos:
            for b in range(blocks):
                # same seeds for every combo in a field: each player faces the same deals
                jobs.append((*c, field, zlib.crc32(f'{field}-{b}'.encode()), N // blocks))
                keys.append((field, c))
    with Pool() as pool:
        results = pool.map(play_block, jobs, chunksize=1)
    totals = {}
    for k, w in zip(keys, results):
        totals[k] = totals.get(k, 0) + w
    games = (N // blocks) * blocks
    rows = []
    for (field, (h, c, m, t)), w in totals.items():
        rate = w / games
        rows.append({'field': field, 'honest': int(h), 'count': int(c), 'memory': int(m), 'trick': int(t),
                     'player': ToolkitBot.label(h, c, m, t), 'win_rate': round(rate, 4),
                     'ci95': round(1.96 * (rate * (1 - rate) / games) ** 0.5, 4), 'games': games})
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'exp6_toolkit.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r['field'], r['trick'], -r['win_rate'])))

    # average effect of switching each tool on, over every combination of the others
    effects = []
    for field in FIELDS:
        sub = [r for r in rows if r['field'] == field]
        for tool in ('honest', 'count', 'memory', 'trick'):
            on = [r['win_rate'] for r in sub if r[tool]]
            off = [r['win_rate'] for r in sub if not r[tool]]
            effects.append({'field': field, 'tool': tool, 'effect_pts': round((sum(on) / len(on) - sum(off) / len(off)) * 100, 2)})
    with open(os.path.join(OUT, 'exp6_effects.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['field', 'tool', 'effect_pts'])
        w.writeheader()
        w.writerows(effects)

    for field in FIELDS:
        print(f'\n== vs {FIELD_LABEL[field]} (fair share 25%) ==')
        for r in sorted([r for r in rows if r['field'] == field], key=lambda r: -r['win_rate']):
            print(f"  {r['player']:34s} {r['win_rate']:6.1%} ± {r['ci95']:.1%}")
        print('  average effect of each tool:',
              ', '.join(f"{e['tool']} {e['effect_pts']:+.1f} pts" for e in effects if e['field'] == field))
    print(f'\n{len(FIELDS) * len(combos) * games:,} games in {time.time() - t0:.0f}s')
