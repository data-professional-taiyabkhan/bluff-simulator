"""An LLM player for the Bluff simulator, through OpenRouter (any model).

The model gets exactly what a person at the table would know: its own hand, everyone's
card counts, the current claim and the public log of this game (claims, skips, checks,
what each check revealed, who picked up). It never sees anyone else's cards.

Every decision is logged with the model's one-line reason. If an answer can't be used,
the player makes CounterBot's move instead and counts it in `fallbacks`, so a run never
quietly turns into a different bot.
"""
import json
import re
from collections import Counter

from .bots import CounterBot
from .engine import RANKS

SYSTEM = "You are an expert player of the card game Bluff. You play to win. You answer with JSON only."

RULES = """Rules of this table:
- 52 cards, 4 of each rank (A 2 3 4 5 6 7 8 9 10 J Q K). Cards are played face down; every play claims
  that all its cards are the current rank. You may lie.
- On your turn you may CHECK the previous player's last play, SKIP, or PLAY 1-4 cards claiming the current rank.
  Only the next player after a play may check it, and skips leave that last play open to be checked.
- A check reveals only the last play. If any card is not the claimed rank, whoever played it picks up the
  WHOLE pile. If every card was the claimed rank, the checker picks up the whole pile.
- Whoever wins a check opens a fresh round and picks the rank.
- If the turn comes back to the round's opener with no check, they either keep playing the same rank on top,
  or discard the pile and open a fresh round.
- You win when your last cards are played and the next player does not catch them as a lie.
- Useful facts: claims that need more than 4 copies of a rank (counting the ones you hold) must be lies.
  A player who skipped on a rank probably had none of it. Picking up a pile costs a lot."""


def describe_event(e, me):
    who = lambda p: 'You' if p == me else f'P{p}'
    k = e[0]
    if k == 'open':
        return f'{who(e[1])} opened a round: rank {e[2]}'
    if k == 'play':
        return f'{who(e[1])} claimed {e[3]} x {e[2]}'
    if k == 'skip':
        return f'{who(e[1])} skipped'
    if k == 'continue':
        return f'Back to {who(e[1])} with no check; kept playing {e[2]}'
    if k == 'discard':
        return f'Back to {who(e[1])} with no check; {e[2]} cards discarded'
    if k == 'check':
        _, c, t, r, truthful, revealed, loser, n = e[:8]
        return (f'{who(c)} checked {who(t)}\'s claim of {r}: revealed {" ".join(revealed)} -> '
                f'{"TRUE" if truthful else "LIE"}; {who(loser)} picked up {n} cards')
    return str(e)


def parse_json(text):
    text = re.sub(r'```(json)?', '', text or '')
    m = re.search(r'\{.*\}', text, re.S)
    if not m:
        raise ValueError('no JSON in answer')
    return json.loads(m.group(0))


class LLMBot(CounterBot):
    history_len = 70

    def __init__(self, client, name=None):
        self.client = client
        self.name = name or 'LLM'
        self.calls = 0
        self.fallbacks = Counter()
        self.fallback_log = []
        self.decisions = []
        self.game = None

    def reset(self, me, n, rng):
        super().reset(me, n, rng)
        self.log = []
        self._turn = None

    def observe(self, event):
        self.log.append(describe_event(event, self.me))

    # ---------------------------------------------------------------- model call
    def _state(self, view):
        hand = Counter(r for _, r in view.hand)
        hand_txt = ', '.join(f'{c} x {r}' for r, c in sorted(hand.items(), key=lambda x: RANKS.index(x[0])))
        sizes = ', '.join(('You' if p == self.me else f'P{p}') + f' {s}' for p, s in view.hand_sizes.items())
        last = 'none'
        if view.last_play:
            p, r, c = view.last_play
            last = f"{'You' if p == self.me else f'P{p}'} claimed {c} x {r}"
        log = self.log[-self.history_len:]
        return (f"You are P{self.me}. Seats play in order P0, P1, ... P{view.n - 1}, then back to P0. "
                f"The player after you is P{view.next_player}.\n"
                f"Your hand ({len(view.hand)} cards): {hand_txt}\n"
                f"Cards in hand: {sizes}\n"
                f"Current rank: {view.rank or 'none'}. Pile: {view.pile_count} cards. Last play: {last}.\n"
                f"Public log of this game, oldest first:\n- " + ('\n- '.join(log) if log else '(nothing yet)'))

    def _ask(self, view, question, example, kind):
        prompt = f"{RULES}\n\n{self._state(view)}\n\n{question}\nReply with JSON only, for example {example}. " \
                 f"\"why\" is one short sentence (under 20 words) explaining your decision."
        self.calls += 1
        raw = self.client.chat(prompt, system=SYSTEM)
        ans = parse_json(raw)
        self.decisions.append({'event': len(self.game.events) if self.game else None, 'kind': kind,
                               'answer': {k: v for k, v in ans.items() if k in ('action', 'cards', 'rank', 'why')},
                               'hand': len(view.hand), 'pile': view.pile_count, 'last': view.last_play,
                               'rank': view.rank})
        return ans

    def _fallback(self, kind, err):
        self.fallbacks[kind] += 1
        self.fallback_log.append({'event': len(self.game.events) if self.game else None, 'kind': kind,
                                  'error': str(err)[:160]})

    def _cards_for(self, view, ranks):
        pool, out = list(view.hand), []
        for r in (ranks or [])[:4]:
            r = str(r).strip().upper()
            pick = next((c for c in pool if c[1] == r), None)
            if pick:
                out.append(pick)
                pool.remove(pick)
        return out

    def _turn_decision(self, view, can_check):
        q = ('It is your turn. Choose: CHECK the last play, SKIP, or PLAY 1-4 cards from your hand '
             f'(all claimed as {view.rank}).' if can_check else
             f'It is your turn. Choose: SKIP, or PLAY 1-4 cards from your hand (all claimed as {view.rank}).')
        return self._ask(view, q, '{"action": "play", "cards": ["7", "7"], "why": "..."}', 'turn')

    # ---------------------------------------------------------------- decisions the engine asks for
    def challenge(self, view):
        try:
            ans = self._turn_decision(view, can_check=True)
            if str(ans.get('action', '')).lower().startswith('check'):
                self._turn = None
                return True
            self._turn = ans
            return False
        except Exception as e:
            self._fallback('turn', e)
            self._turn = None
            return super().challenge(view)

    def play_or_skip(self, view):
        ans, self._turn = self._turn, None
        try:
            if ans is None:
                ans = self._turn_decision(view, can_check=False)
            if str(ans.get('action', '')).lower().startswith('skip'):
                return None
            cards = self._cards_for(view, ans.get('cards'))
            if cards:
                return cards
            err = f"cards not in hand: {ans.get('cards')}"
        except Exception as e:
            err = e
        self._fallback('play', err)
        return super().play_or_skip(view)

    def open_round(self, view, forced_rank=None):
        try:
            q = (f'You open the game. The rank must be {forced_rank}. Which 1-4 cards from your hand do you put down?'
                 if forced_rank else
                 'You open a new round. Choose the rank to claim and the 1-4 cards from your hand to put down '
                 '(they may or may not be that rank).')
            ans = self._ask(view, q, '{"rank": "9", "cards": ["9", "9", "4"], "why": "..."}', 'open')
            rank = forced_rank or str(ans.get('rank', '')).strip().upper()
            cards = self._cards_for(view, ans.get('cards'))
            if rank in RANKS and cards:
                return rank, cards
            err = f"bad opening: rank {rank} cards {ans.get('cards')}"
        except Exception as e:
            err = e
        self._fallback('open', err)
        return super().open_round(view, forced_rank)

    def full_circle(self, view):
        try:
            ans = self._ask(view, f'Nobody checked and the turn is back to you, the round\'s opener. Choose: KEEP '
                                  f'playing {view.rank} (put 1-4 cards on top) or DISCARD the pile and open a fresh round.',
                            '{"action": "keep", "cards": ["K"], "why": "..."}', 'full_circle')
            if str(ans.get('action', '')).lower().startswith('keep'):
                return self._cards_for(view, ans.get('cards')) or None
            return None
        except Exception as e:
            self._fallback('full_circle', e)
            return super().full_circle(view)
