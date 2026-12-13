"""Find real moments in the LLM runs for the video: catches, bluffs, mistakes, wins.
Usage: python video/pick_moments.py [model-file-stem]   prints candidates with the model's reasons."""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DISPLAY = {'Random': 'Coin-flipper'}


def replay_state(rec):
    """Hand counts and pile size before every event index."""
    n = len(rec['seats'])
    counts = [52 // n + (1 if i < 52 % n else 0) for i in range(n)]
    pile = 0
    states = []
    for e in rec['events']:
        states.append((list(counts), pile))
        k = e[0]
        if k == 'play':
            counts[e[1]] -= e[3]
            pile += e[3]
        elif k == 'check':
            counts[e[6]] += e[7]
            pile = 0
        elif k == 'discard':
            pile = 0
    states.append((list(counts), pile))
    return states


def candidates(path):
    out = []
    for line in open(path, encoding='utf-8'):
        rec = json.loads(line)
        label = next(s for s in rec['seats'] if s not in ('Shark', 'Counter', 'Random'))
        me = rec['seats'].index(label)
        ev = rec['events']
        states = replay_state(rec)
        for dcs in rec['decisions']:
            i = dcs['event']
            if i is None or i >= len(ev):
                continue
            e = ev[i]
            why = dcs['answer'].get('why', '')
            counts, pile = states[i]
            base = {'game': rec['game'], 'winner': rec['winner'], 'label': label, 'me': me, 'index': i,
                    'seats': [DISPLAY.get(s, s) for s in rec['seats']], 'counts': counts, 'pile': pile, 'why': why}
            if e[0] == 'check' and e[1] == me:
                _, c, t, r, truthful, revealed, loser, n = e[:8]
                last = None
                for j in range(i - 1, -1, -1):
                    if ev[j][0] == 'play' and ev[j][1] == t:
                        last = ev[j]
                        break
                out.append({**base, 'type': 'catch' if not truthful else 'wrong_check', 'target': t, 'rank': r,
                            'revealed': revealed, 'truthful': truthful, 'pile_after': n,
                            'claim': f'P{t} claimed {last[3]} x {r}' if last else ''})
            elif e[0] == 'play' and e[1] == me and dcs['kind'] in ('turn', 'open', 'full_circle'):
                real = [c[1] for c in e[4]] if len(e) > 4 else []
                honest = all(x == e[2] for x in real)
                nxt = ev[i + 1] if i + 1 < len(ev) else None
                caught = False
                for f in ev[i + 1:]:
                    if f[0] == 'check':
                        caught = f[2] == me and not f[4]
                        break
                    if f[0] in ('play', 'discard', 'open'):
                        break
                out.append({**base, 'type': 'bluff' if not honest else 'honest_play', 'rank': e[2], 'count': e[3],
                            'real': real, 'caught': caught, 'last_card': counts[me] - e[3] == 0})
            elif dcs['kind'] == 'open' and i + 1 < len(ev) and ev[i][0] == 'open' and ev[i + 1][0] == 'play':
                e2 = ev[i + 1]
                real = [c[1] for c in e2[4]] if len(e2) > 4 else []
                out.append({**base, 'type': 'open_bluff' if not all(x == e2[2] for x in real) else 'open_honest',
                            'rank': e2[2], 'count': e2[3], 'real': real, 'index': i + 1,
                            'counts': states[i + 1][0], 'pile': states[i + 1][1]})
    return out


if __name__ == '__main__':
    stem = sys.argv[1] if len(sys.argv) > 1 else '*'
    for path in sorted(glob.glob(os.path.join(ROOT, 'results', 'llm_runs', f'{stem}.jsonl'))):
        cs = candidates(path)
        print(f'\n===== {os.path.basename(path)}: {len(cs)} moments')
        for typ in ('catch', 'wrong_check', 'bluff', 'open_bluff'):
            sub = [c for c in cs if c['type'] == typ]
            print(f'--- {typ}: {len(sub)}')
            for c in sub[:14]:
                extra = (f"revealed {c.get('revealed')} pile {c.get('pile_after')}" if 'revealed' in c
                         else f"claims {c.get('count')} x {c.get('rank')} real {c.get('real')} caught={c.get('caught')}")
                print(f"  g{c['game']:>3} ev{c['index']:>3} won={c['winner'] == c['label']} | {extra} | {c['why'][:120]}")
