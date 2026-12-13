# Taiyab's game with the bugs fixed, written in his own style and using his helper functions.
# This file is the source of the "fixed" cells in the notebook. Run it as a test harness too.
from itertools import product
import random

colour = ['Diamond', 'Spade', 'Hearts', 'Club']
card = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'K', 'Q', 'J', 'A']


def who_has(players, card):
    p = None
    for key in players:
        if card in players[key]:
            p = key
    return p


def next_player(players, curr_player):
    if curr_player == list(players.keys())[-1]:
        return list(players.keys())[0]
    else:
        return list(players.keys())[list(players.keys()).index(curr_player) + 1]


def if_player_has(players, curr_player, curr_card):
    for c in players[curr_player]:
        if c[1] == curr_card:
            return True
    return False


def decide():
    return random.randint(0, 1)


def remove_card_if_present(players, curr_player, curr_card, curr_dec):
    for c in players[curr_player]:
        if c[1] == curr_card:
            players[curr_player].remove(c)
            curr_dec.append(c)
            return True
    return False


def remove_random_card(players, curr_player, curr_card, curr_dec):
    r = random.choice(players[curr_player])
    players[curr_player].remove(r)
    curr_dec.append(r)
    return False


def continue_game(players, curr_card, curr_player, curr_dec):
    num_cards = random.randint(1, 4)          # FIX: was `n`, which overwrote the number of players
    for i in range(num_cards):
        if len(players[curr_player]) == 0:    # FIX: never pick from an empty hand
            break
        if if_player_has(players, curr_player, curr_card):
            if decide():
                remove_card_if_present(players, curr_player, curr_card, curr_dec)
            else:
                remove_random_card(players, curr_player, curr_card, curr_dec)
        else:
            remove_random_card(players, curr_player, curr_card, curr_dec)


def whole_pile(deck):
    """NEW: every card in the middle, from every play in this round."""
    return [c for play in deck for c in play]


def choose_new_card(players, player, uniqueCards):
    """Same rule as before: half the time a rank you hold, otherwise any rank."""
    if decide():
        return random.choice(players[player])[1]
    return random.choice(uniqueCards)[1]


def run_game(n, seed=None, verbose=True):
    if seed is not None:
        random.seed(seed)
    uniqueCards = list(product(colour, card))
    random.shuffle(uniqueCards)
    players = {i + 1: [] for i in range(n)}
    for counter, c in enumerate(uniqueCards):
        players[counter % n + 1].append(c)

    deck = []          # plays in the middle, one list per play
    discard = []       # NEW: piles thrown away when a round goes all the way round
    curr_dec = []

    # ---- first play: the ace of spades holder opens with Aces (unchanged logic) ----
    curr_player = who_has(players, ('Spade', 'A'))
    curr_card = 'A'
    num_cards = random.randint(1, 4)
    for i in range(num_cards):
        if decide() and ('Spade', 'A') in players[curr_player]:
            players[curr_player].remove(('Spade', 'A'))
            curr_dec.append(('Spade', 'A'))
        else:
            options = [c for c in players[curr_player] if c != ('Spade', 'A')] or players[curr_player]
            r = random.choice(options)
            players[curr_player].remove(r)
            curr_dec.append(r)
    deck.append(curr_dec)
    curr_dec = []

    last_player = curr_player      # NEW: who made the last play. Skips never change this.
    round_starter = curr_player    # NEW: who opened this round
    turn = next_player(players, curr_player)   # whose turn it is now
    if verbose:
        print(f"Player {last_player} opens, claiming {len(deck[-1])} x {curr_card}: {deck[-1]}")

    winner = None
    steps = 0
    while winner is None:
        steps += 1
        if steps > 5000:
            raise RuntimeError("game did not finish")

        # ---- 1. the player whose turn it is may CHECK the last play ----
        if last_player != turn and decide() and decide():   # 25% check; never your own play
            liar = any(c[1] != curr_card for c in deck[-1])
            loser = last_player if liar else turn          # FIX: the person who PLAYED, not the last skipper
            pile = whole_pile(deck)                         # FIX: loser takes the WHOLE pile
            players[loser].extend(pile)
            if verbose:
                print(f"  Player {turn} CHECKS Player {last_player}: {deck[-1]} -> "
                      f"{'LIE' if liar else 'TRUE'}. Player {loser} picks up {len(pile)} cards")
            deck = []
            if not liar and len(players[last_player]) == 0:
                winner = last_player                        # honest last card survives the check
                break
            # the winner of the check opens a fresh round with a new card
            opener = turn if liar else last_player
            curr_card = choose_new_card(players, opener, uniqueCards)
            continue_game(players, curr_card, opener, curr_dec)
            deck.append(curr_dec); curr_dec = []
            last_player = round_starter = opener
            turn = next_player(players, opener)
            if verbose:
                print(f"Player {opener} opens a new round, claiming {len(deck[-1])} x {curr_card}: {deck[-1]}")
            continue

        # ---- nobody checked. If the last player has no cards left, they win ----
        if len(players[last_player]) == 0:
            winner = last_player
            break

        # ---- 2. full circle: back to the round starter with no check ----
        #      they either keep playing the same card on top, or discard and open a fresh round
        if turn == round_starter and decide():
            continue_game(players, curr_card, turn, curr_dec)
            deck.append(curr_dec); curr_dec = []
            last_player = turn
            if verbose:
                print(f"Back to Player {turn}: keeps going, claiming {len(deck[-1])} more x {curr_card}: {deck[-1]}")
            turn = next_player(players, turn)
            continue
        if turn == round_starter:
            discard.extend(whole_pile(deck))
            if verbose:
                print(f"  Back to Player {turn} with no check: {len(whole_pile(deck))} cards discarded")
            deck = []
            curr_card = choose_new_card(players, turn, uniqueCards)
            continue_game(players, curr_card, turn, curr_dec)
            deck.append(curr_dec); curr_dec = []
            last_player = round_starter = turn
            if verbose:
                print(f"Player {turn} opens a new round, claiming {len(deck[-1])} x {curr_card}: {deck[-1]}")
            turn = next_player(players, turn)
            continue

        # ---- 3. SKIP or PLAY ----
        if decide():                                         # 50% skip, same as the original
            if verbose:
                print(f"  Player {turn} SKIPS (rank is {curr_card})")
            turn = next_player(players, turn)                # last_player is NOT changed
            continue

        continue_game(players, curr_card, turn, curr_dec)
        deck.append(curr_dec); curr_dec = []
        last_player = turn
        if verbose:
            print(f"Player {turn} claims {len(deck[-1])} x {curr_card}: {deck[-1]}")
        turn = next_player(players, turn)

    if verbose:
        print("\nAND THE WINNER IS PLAYER:", winner)
    total = sum(len(h) for h in players.values()) + len(whole_pile(deck)) + len(discard)
    return winner, steps, total


if __name__ == '__main__':
    run_game(5, seed=7, verbose=True)
    import collections
    bad = 0
    wins = collections.Counter()
    for n in range(3, 11):
        for s in range(3000):
            w, steps, total = run_game(n, seed=s, verbose=False)
            if total != 52:
                bad += 1
            wins[n] += 1
    print("\ngames:", sum(wins.values()), "card-count errors:", bad)
