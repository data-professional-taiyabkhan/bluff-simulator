"""Bluff game engine.

House rules (Taiyab's table):
- The player holding the ace of spades opens the first round, claiming Aces.
- Whoever opens a round picks the rank. Everyone after claims that same rank.
- On your turn you can CHECK the last play, SKIP, or PLAY 1-4 cards face down.
- A check reveals only the last play. The liar (or, if it was true, the checker)
  picks up the WHOLE pile. The winner of the check opens a fresh round.
- If the turn comes all the way back to the round's opener with no check,
  that player chooses: discard the pile and open a fresh round, or keep
  playing the same rank on top of the pile (the "second four aces" trick).
- You win when you have played your last card and the next player does not
  catch it as a lie.

The engine is the referee: it is the only thing that sees every hand.
Players only see their own hand plus the PUBLIC event log, exactly like a real table.
"""
import random
from collections import Counter

SUITS = ['Diamond', 'Spade', 'Hearts', 'Club']
RANKS = ['A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K']
START_CARD = ('Spade', 'A')


class View:
    """What one player is allowed to know when it has to decide."""

    def __init__(self, game, me):
        self.me = me
        self.n = game.n
        self.hand = list(game.hands[me])
        self.hand_sizes = {p: len(h) for p, h in game.hands.items()}
        self.rank = game.rank
        self.pile_count = sum(len(c) for _, _, c in game.pile)
        self.last_play = None
        if game.pile:
            p, r, c = game.pile[-1]
            self.last_play = (p, r, len(c))       # who, claimed rank, how many. Never the cards.
        self.round_starter = game.round_starter
        self.next_player = game.next_of(me)

    def my_count(self, rank):
        return sum(1 for _, r in self.hand if r == rank)


class Game:
    def __init__(self, bots, seed=None, max_steps=3000, record=False):
        self.rng = random.Random(seed)
        self.n = len(bots)
        self.bots = bots
        self.max_steps = max_steps
        self.record = record
        self.events = []                      # the public log
        self.stats = {p: Counter() for p in range(self.n)}

        deck = [(s, r) for s in SUITS for r in RANKS]
        self.rng.shuffle(deck)
        self.hands = {p: [] for p in range(self.n)}
        for i, c in enumerate(deck):
            self.hands[i % self.n].append(c)

        self.pile = []        # list of (player, claimed_rank, cards)
        self.discard = []
        self.rank = None
        self.round_starter = None
        self.starter = next(p for p, h in self.hands.items() if START_CARD in h)
        for p, b in enumerate(bots):
            b.reset(p, self.n, random.Random(self.rng.random()))

    # ---------------------------------------------------------------- helpers
    def next_of(self, p):
        return (p + 1) % self.n

    def emit(self, event):
        self.events.append(event)
        for b in self.bots:
            b.observe(event)

    def pile_cards(self):
        return [c for _, _, cs in self.pile for c in cs]

    def _take(self, p, cards):
        hand = self.hands[p]
        for c in cards:
            hand.remove(c)          # raises if a bot tries to play a card it does not hold

    def _clean_play(self, p, cards):
        """Accept 1-4 distinct cards the player actually holds; fall back sensibly."""
        hand = self.hands[p]
        seen, ok = set(), []
        for c in cards or []:
            if c in hand and c not in seen:
                ok.append(c); seen.add(c)
        ok = ok[:4]
        if not ok:
            ok = [hand[0]]
        return ok

    def _play(self, p, rank, cards):
        cards = self._clean_play(p, cards)
        self._take(p, cards)
        self.pile.append((p, rank, cards))
        honest = all(r == rank for _, r in cards)
        self.stats[p]['plays'] += 1
        self.stats[p]['cards_played'] += len(cards)
        if not honest:
            self.stats[p]['bluffs'] += 1
        self.emit(('play', p, rank, len(cards)))
        if self.record:
            self.events[-1] = ('play', p, rank, len(cards), tuple(cards))

    def _open_round(self, p, forced_rank=None):
        view = View(self, p)
        rank, cards = self.bots[p].open_round(view, forced_rank)
        if forced_rank:
            rank = forced_rank
        if rank not in RANKS:
            rank = self.hands[p][0][1]
        self.rank = rank
        self.round_starter = p
        self.emit(('open', p, rank))
        self._play(p, rank, cards)

    # ---------------------------------------------------------------- main loop
    def play(self):
        self._open_round(self.starter, forced_rank='A')
        turn = self.next_of(self.starter)
        winner = None
        steps = 0
        while winner is None:
            steps += 1
            if steps > self.max_steps:
                return self._result(None, steps)
            last_p, last_rank, last_cards = self.pile[-1]

            # 1. CHECK? (never your own play: if everyone skipped back to you, you can't check yourself)
            view = View(self, turn)
            if last_p != turn and self.bots[turn].challenge(view):
                truthful = all(r == last_rank for _, r in last_cards)
                loser = turn if truthful else last_p
                pile = self.pile_cards()
                self.hands[loser].extend(pile)
                self.stats[turn]['checks'] += 1
                if not truthful:
                    self.stats[turn]['checks_right'] += 1
                    self.stats[last_p]['caught'] += 1
                self.stats[loser]['picked_up'] += len(pile)
                self.emit(('check', turn, last_p, last_rank, truthful,
                           tuple(r for _, r in last_cards), loser, len(pile)))
                self.pile = []
                if truthful and not self.hands[last_p]:
                    winner = last_p
                    break
                opener = last_p if truthful else turn
                self._open_round(opener)
                turn = self.next_of(opener)
                continue

            # No check: a player who just emptied their hand has won.
            if not self.hands[last_p]:
                winner = last_p
                break

            # 2. Full circle: back to the opener with no check.
            #    They either keep playing the same rank on top, or discard and open fresh.
            if turn == self.round_starter:
                cards = self.bots[turn].full_circle(view)
                if cards:
                    self.emit(('continue', turn, self.rank))
                    self._play(turn, self.rank, cards)
                    turn = self.next_of(turn)
                    continue
                self.discard.extend(self.pile_cards())
                self.emit(('discard', turn, sum(len(c) for _, _, c in self.pile)))
                self.pile = []
                self._open_round(turn)
                turn = self.next_of(turn)
                continue

            # 3. SKIP or PLAY
            cards = self.bots[turn].play_or_skip(view)
            if not cards:
                self.stats[turn]['skips'] += 1
                self.emit(('skip', turn, self.rank))
            else:
                self._play(turn, self.rank, cards)
            turn = self.next_of(turn)

        return self._result(winner, steps)

    def _result(self, winner, steps):
        total = sum(len(h) for h in self.hands.values()) + len(self.pile_cards()) + len(self.discard)
        assert total == 52, f"card count broken: {total}"
        return {'winner': winner, 'steps': steps, 'starter': self.starter,
                'stats': self.stats, 'events': self.events if self.record else None}
