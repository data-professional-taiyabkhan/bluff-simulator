"""Experiments: run many games with seats shuffled, collect win rates and behaviour."""
import math
import random
from collections import Counter, defaultdict

from .engine import Game


def run(factories, games=10000, seed=0):
    """factories: list of (label, callable returning a bot). Seats are shuffled every game.
    Returns per-label win counts, seats played and summed behaviour stats."""
    rng = random.Random(seed)
    wins, seats = Counter(), Counter()
    behaviour = defaultdict(Counter)
    steps = []
    for g in range(games):
        order = list(factories)
        rng.shuffle(order)
        labels = [lab for lab, _ in order]
        bots = [make() for _, make in order]
        result = Game(bots, seed=rng.random()).play()
        if result['winner'] is None:
            continue
        steps.append(result['steps'])
        for p, lab in enumerate(labels):
            seats[lab] += 1
            behaviour[lab].update(result['stats'][p])
        wins[labels[result['winner']]] += 1
    rows = []
    for lab in dict.fromkeys(l for l, _ in factories):
        n = seats[lab]
        rate = wins[lab] / n if n else 0
        se = math.sqrt(rate * (1 - rate) / n) if n else 0
        b = behaviour[lab]
        rows.append({
            'player': lab,
            'win_rate': rate,
            'ci95': 1.96 * se,
            'seats': n,
            'check_accuracy': b['checks_right'] / b['checks'] if b['checks'] else float('nan'),
            'bluff_rate': b['bluffs'] / b['plays'] if b['plays'] else float('nan'),
            'caught_rate': b['caught'] / b['bluffs'] if b['bluffs'] else float('nan'),
            'checks_per_game': b['checks'] / n if n else 0,
        })
    return rows, (sum(steps) / len(steps) if steps else float('nan'))
