"""The LLM table with a bot in the LLM's seat, for comparison: results/llm_reference.csv.
Table: [seat], Shark (count + memory + trick), Counter, coin-flipper; seats shuffled every game."""
import csv
import math
import os
import random

from bluff import Game, RandomBot, CounterBot, ToolkitBot

ROOT = os.path.dirname(os.path.abspath(__file__))
N = int(os.environ.get('GAMES', 20000))
SEATS = {
    'coin-flipper': RandomBot,
    'Counter': CounterBot,
    'No tools': lambda: ToolkitBot(),
    'Honest + Count + Memory': lambda: ToolkitBot(honest=True, count=True, memory=True),
    'Shark': lambda: ToolkitBot(count=True, memory=True, trick=True),
}

rows = []
for label, make in SEATS.items():
    rng = random.Random(7)
    wins = 0
    for _ in range(N):
        me = make()
        bots = [me, ToolkitBot(count=True, memory=True, trick=True, name='Shark'), CounterBot(), RandomBot()]
        rng.shuffle(bots)
        r = Game(bots, seed=rng.random()).play()
        wins += r['winner'] is not None and bots[r['winner']] is me
    p = wins / N
    rows.append({'seat': label, 'win_rate': round(p, 4), 'ci95': round(1.96 * math.sqrt(p * (1 - p) / N), 4), 'games': N})
    print(f'{label:26s} {p:.1%}')
with open(os.path.join(ROOT, 'results', 'llm_reference.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
