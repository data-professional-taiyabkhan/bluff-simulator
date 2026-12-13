"""Record a real game with every player's reason for each check, for the video."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bluff import Game, RandomBot, HonestBot, CounterBot, MemoryBot, TricksterBot


WORD = {'A': 'Aces', 'K': 'Kings', 'Q': 'Queens', 'J': 'Jacks'}


def plural(rank, n=2):
    if n == 1:
        return {'A': 'Ace', 'K': 'King', 'Q': 'Queen', 'J': 'Jack'}.get(rank, rank)
    return WORD.get(rank, rank + 's')


def reasons_mixin(base):
    class R(base):
        def challenge(self, view):
            p, rank, count = view.last_play
            decision = super().challenge(view)
            if decision:
                mine = view.my_count(rank)
                if isinstance(self, MemoryBot):
                    others = sum(self.known[q][rank] for q in range(self.n) if q not in (p, self.me))
                    seen = mine + others
                else:
                    seen = mine
                if isinstance(self, CounterBot) and count + seen > 4:
                    why = f"It holds {seen} {plural(rank, seen)} itself, so {count} more is impossible"
                elif isinstance(self, CounterBot) and view.hand_sizes[p] == 0:
                    why = "Last card. Always check: if it's true they win anyway"
                elif isinstance(self, MemoryBot) and rank in self.lacks[p]:
                    why = f"They skipped on {plural(rank)} earlier. Now they have some?"
                elif isinstance(self, MemoryBot):
                    why = (f"Their record: caught lying {self.lies[p]} of {self.checked[p]} time{'s' if self.checked[p] != 1 else ''}"
                           if self.checked[p] else f"{count} of a kind, from someone with no record yet")
                elif isinstance(self, RandomBot):
                    why = "Coin flip"
                else:
                    why = "A hunch"
                self.game.reasons[len(self.game.events)] = why
            return decision
    R.name = base.name
    return R


def record(order, seed):
    bots = [reasons_mixin(c)() for c in order]
    g = Game(bots, seed=seed, record=True)
    g.reasons = {}
    for b in bots:
        b.game = g
    # snapshot hand sizes after every event
    sizes = []
    orig_emit = g.emit

    def emit(event):
        orig_emit(event)
        sizes.append(None)
    g.emit = emit
    start_hands = {p: [r for _, r in h] for p, h in g.hands.items()}
    result = g.play()
    return g, bots, result, start_hands


def describe(g, bots, result):
    """Turn the event log into a list of steps with hand counts (replayed, not guessed)."""
    n = len(bots)
    counts = {p: 0 for p in range(n)}
    # rebuild counts by replaying from the deal: 52 cards dealt round robin
    for i in range(52):
        counts[i % n] += 1
    pile = 0
    steps = []
    rank = None
    for i, e in enumerate(g.events):
        k = e[0]
        step = {'kind': k}
        if k == 'open':
            rank = e[2]
            step.update(player=e[1], rank=rank)
        elif k == 'continue':
            step.update(player=e[1], rank=e[2])
        elif k == 'play':
            p, r, c, cards = e[1], e[2], e[3], e[4]
            counts[p] -= c
            pile += c
            step.update(player=p, rank=r, count=c, real=[x[1] for x in cards],
                        honest=all(x[1] == r for x in cards))
        elif k == 'skip':
            step.update(player=e[1], rank=e[2])
        elif k == 'check':
            _, checker, target, r, truthful, revealed, loser, pile_n = e
            counts[loser] += pile_n
            step.update(player=checker, target=target, rank=r, truthful=truthful, revealed=list(revealed),
                        loser=loser, pile=pile_n, why=g.reasons.get(i, ''))
            pile = 0
        elif k == 'discard':
            step.update(player=e[1], pile=e[2])
            pile = 0
        step['counts'] = dict(counts)
        step['pile_after'] = pile
        steps.append(step)
    return steps


if __name__ == '__main__':
    # find a game that shows the story: the trick springing, Memory catching a lie with a reason, not too long
    import itertools
    best = None
    seat_orders = [
        [TricksterBot, CounterBot, MemoryBot, HonestBot, RandomBot],
        [TricksterBot, RandomBot, MemoryBot, CounterBot, HonestBot],
        [TricksterBot, HonestBot, CounterBot, MemoryBot, RandomBot],
    ]
    for oi, order in enumerate(seat_orders):
        # the published video uses seat order 1, seed 2191 (found by searching seeds 0-3999)
        for seed in (range(2191, 2192) if oi == 1 else []):
            g, bots, res, hands = record(order, seed)
            if res['winner'] is None:
                continue
            ev = g.events
            T = 0
            sprung = any(e[0] == 'check' and e[2] == T and e[4] and e[7] >= 8 for e in ev)
            cont = any(e[0] == 'continue' and e[1] == T for e in ev)
            mem = order.index(MemoryBot)
            smart = [g.reasons.get(i, '') for i, e in enumerate(ev)
                     if e[0] == 'check' and e[1] == mem and not e[4]]
            smart_reason = any(('skipped' in s) or ('impossible' in s) for s in smart)
            winner_name = bots[res['winner']].name
            score = (sprung and cont) * 3 + smart_reason * 2 + (winner_name in ('Memory', 'Trickster'))
            if 22 <= len(ev) <= 40 and score >= 5:
                cand = (len(ev), oi, seed, winner_name)
                if best is None or cand < best:
                    best = cand
    print('best:', best)
    if best:
        _, oi, seed, _ = best
        order = seat_orders[oi]
        g, bots, res, hands = record(order, seed)
        steps = describe(g, bots, res)
        out = {'players': [b.name for b in bots], 'seed': seed, 'winner': res['winner'],
               'start_hands': hands, 'steps': steps}
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'replay.json')
        json.dump(out, open(path, 'w'), indent=1)
        for s in steps:
            print(s)
