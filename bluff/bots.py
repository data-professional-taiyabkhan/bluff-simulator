"""Players for the Bluff simulator.

Every player only gets a View (its own hand + public table facts) and the public
event log. None of them can see anyone else's cards.

  RandomBot   Taiyab's original logic: coin flips for check / skip / play / lie.
  HonestBot   Plays real cards when it has them, skips when it does not, checks now and then.
  CounterBot  Knows its own hand. Calls a claim that is impossible given its own cards
              ("you say four 7s, but I hold a 7").
  MemoryBot   CounterBot plus a memory of the public log:
                - who skipped on which rank   ("skipped on 7s, now claims 7s -> suspicious")
                - which cards were revealed and who picked them up
                - each player's track record of lies caught
"""
from collections import Counter, defaultdict

from .engine import RANKS


class Bot:
    name = 'Base'

    def reset(self, me, n, rng):
        self.me, self.n, self.rng = me, n, rng

    def observe(self, event):
        pass

    # helpers shared by the bots
    @staticmethod
    def real_cards(view, rank):
        return [c for c in view.hand if c[1] == rank]

    @staticmethod
    def best_rank(view):
        counts = Counter(r for _, r in view.hand)
        return max(counts, key=lambda r: (counts[r], RANKS.index(r)))

    @staticmethod
    def spare_card(view, avoid_rank=None):
        """The card we least mind losing: a rank we hold fewest copies of."""
        counts = Counter(r for _, r in view.hand)
        options = [c for c in view.hand if c[1] != avoid_rank] or view.hand
        return min(options, key=lambda c: (counts[c[1]], RANKS.index(c[1])))


# ------------------------------------------------------------------ Random
class RandomBot(Bot):
    """Taiyab's original coin-flip player (check 25%, otherwise skip half the time)."""
    name = 'Random'

    def _cards(self, view, rank):
        hand = list(view.hand)
        k = min(self.rng.randint(1, 4), len(hand))
        chosen = []
        for _ in range(k):
            real = [c for c in hand if c[1] == rank]
            pick = real[0] if (real and self.rng.random() < 0.5) else self.rng.choice(hand)
            chosen.append(pick)
            hand.remove(pick)
        return chosen

    def open_round(self, view, forced_rank=None):
        if forced_rank:
            rank = forced_rank
        elif self.rng.random() < 0.5:
            rank = self.rng.choice(view.hand)[1]
        else:
            rank = self.rng.choice(RANKS)
        return rank, self._cards(view, rank)

    def challenge(self, view):
        return self.rng.random() < 0.25

    def play_or_skip(self, view):
        if self.rng.random() < 0.5:
            return None
        return self._cards(view, view.rank)


# ------------------------------------------------------------------ Honest
class HonestBot(Bot):
    name = 'Honest'

    def open_round(self, view, forced_rank=None):
        rank = forced_rank or self.best_rank(view)
        real = self.real_cards(view, rank)
        return rank, (real[:4] if real else [self.spare_card(view)])

    def challenge(self, view):
        return self.rng.random() < 0.15

    def play_or_skip(self, view):
        real = self.real_cards(view, view.rank)
        return real[:4] if real else None


# ------------------------------------------------------------------ Counter
class CounterBot(Bot):
    name = 'Counter'
    base_check = 0.10
    bluff_pile_limit = 6

    def open_round(self, view, forced_rank=None):
        rank = forced_rank or self.best_rank(view)
        real = self.real_cards(view, rank)
        return rank, (real[:4] if real else [self.spare_card(view, rank)])

    def impossible(self, view, extra_known=0):
        p, rank, count = view.last_play
        return count + view.my_count(rank) + extra_known > 4

    def challenge(self, view):
        p, rank, count = view.last_play
        if self.impossible(view):
            return True
        if view.hand_sizes[p] == 0:          # if they told the truth they win anyway: always check
            return True
        return self.rng.random() < self.base_check

    def play_or_skip(self, view):
        real = self.real_cards(view, view.rank)
        if real:
            return real[:4]
        if view.pile_count <= self.bluff_pile_limit:   # bluff while getting caught is cheap
            return [self.spare_card(view, view.rank)]
        return None


# ------------------------------------------------------------------ Memory
class MemoryBot(CounterBot):
    """Taiyab's idea: a player that remembers the table."""
    name = 'Memory'
    threshold = 0.55
    # switches for experiments: turn one kind of memory off to see what it is worth
    use_skips = True      # remember who skipped on which rank
    use_reveals = True    # remember revealed cards and who picked them up
    use_record = True     # remember each player's history of lies

    def reset(self, me, n, rng):
        super().reset(me, n, rng)
        self.lacks = defaultdict(set)        # player -> ranks they skipped on
        self.known = defaultdict(Counter)    # player -> ranks we KNOW they hold
        self.checked = Counter()             # player -> times their play was checked
        self.lies = Counter()                # player -> times caught lying

    def observe(self, event):
        kind = event[0]
        if kind == 'skip' and self.use_skips:
            _, p, rank = event[:3]
            self.lacks[p].add(rank)
        elif kind == 'play' and self.use_reveals:
            _, p, rank, count = event[:4]
            used = min(count, self.known[p][rank])
            self.known[p][rank] -= used
        elif kind == 'check':
            _, checker, target, rank, truthful, revealed, loser, pile_n = event
            if self.use_record:
                self.checked[target] += 1
                if not truthful:
                    self.lies[target] += 1
            if self.use_reveals:
                for r in revealed:                  # everyone saw these cards go to the loser
                    self.known[loser][r] += 1
            self.lacks[loser].clear()               # a pickup changes everything they hold

    def lie_probability(self, view):
        p, rank, count = view.last_play
        # track record: how often has this player been caught? (starts at 1 in 3)
        prior = (self.lies[p] + 1) / (self.checked[p] + 3)
        score = prior
        if rank in self.lacks[p]:
            score += 0.35                    # skipped on this rank earlier, now claims it
        if count >= 3:
            score += 0.15
        if count == 4:
            score += 0.10
        if self.known[p][rank] >= count:
            score = 0.02                     # we saw them pick these cards up
        return min(score, 0.99)

    def challenge(self, view):
        p, rank, count = view.last_play
        others_known = sum(self.known[q][rank] for q in range(self.n) if q not in (p, self.me))
        if self.impossible(view, others_known):
            return True
        if view.hand_sizes[p] == 0:
            return True
        return self.lie_probability(view) >= self.threshold

    def _safe_to_bluff(self, view):
        nxt = view.next_player
        # if the next player is known to hold this rank, they may catch a bluff by arithmetic
        if self.known[nxt][view.rank] >= 2:
            return False
        if view.hand_sizes[nxt] <= 2:        # someone about to win checks a lot
            return False
        return view.pile_count <= self.bluff_pile_limit

    def play_or_skip(self, view):
        real = self.real_cards(view, view.rank)
        if real:
            return real[:4]
        if self._safe_to_bluff(view):
            return [self.spare_card(view, view.rank)]
        return None

    def open_round(self, view, forced_rank=None):
        if forced_rank:
            return super().open_round(view, forced_rank)
        counts = Counter(r for _, r in view.hand)
        top = max(counts.values())
        # among our biggest sets, open the rank others are least known to hold
        candidates = [r for r, c in counts.items() if c == top]
        rank = min(candidates, key=lambda r: sum(self.known[q][r] for q in range(self.n) if q != self.me))
        return rank, self.real_cards(view, rank)[:4]


ALL_BOTS = {b.name: b for b in (RandomBot, HonestBot, CounterBot, MemoryBot)}
